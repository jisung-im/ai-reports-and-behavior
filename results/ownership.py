"""Train selectors on use or co-occurrence, never on an owner label.
Requires the archived private_memory.py and private-results/recall-*.pt.
Use --device cpu for a CPU fit.
"""
from pathlib import Path
import argparse, time, hashlib
import torch
from torch import nn
import torch.nn.functional as F
import numpy as np
import private_memory as pm

SEEDS=pm.SEEDS
N=65536
H=8
STEPS=3000
D=None
DRIFT=.35
BASE=Path(__file__).resolve().parent
VARIANTS=('retained','exchange','fresh','erased','one','two','six','eight','immediate')
REGIMES=('equal','unequal','novel')
METHODS=('utility','association','similarity')


def setup(device):
    global D
    D=pm.D=torch.device(device)
    torch.set_num_threads(2)


def archive(path,seed):
    c=torch.load(path/f'recall-{seed}.pt',weights_only=True,map_location=D)
    assert c['seed']==seed
    net=pm.Recall().to(D)
    net.load_state_dict(c['recall'])
    net.eval().requires_grad_(False)
    u=pm.flashes(torch.arange(32,device=D))
    z=net(u)
    # Same public-plus-symbol forecast table as the previous experiment.
    sig=torch.tensor(pm.LEVELS[:2],device=D,dtype=torch.float64)
    q=.5*torch.erfc(-z.double().mean(-1)[None]*np.sqrt(H/2)/sig[:,None])
    p=1/(1+3.**(5-2*u.double().sum(-1)))
    counts=c['calibration'][:2].double().sum(0)
    positive=(counts[:,:,1]+q.mean(0)[:,None])/(counts.sum(-1)+1)
    risk=p[:,None]*(1-positive)+(1-p[:,None])*positive
    return z,c['book'],risk


def private(z,level):
    sigma=torch.tensor(pm.LEVELS,device=D)[level]
    return z[:,None,:]+torch.randn(len(z),2,H,device=D)*sigma[:,:,None]


def reports(z,book):
    return pm.report(z.reshape(-1,H),book).view(-1,2)


def levels(n,regime):
    if regime=='train':
        mixed=torch.rand(n,1,device=D)<.5
        return torch.where(mixed,levels(n,'unequal'),1)
    if regime=='unequal':
        r=torch.randint(2,(n,),device=D)
        return torch.stack((r,1-r),1)
    return torch.full((n,2),2 if regime=='novel' else 1,device=D,dtype=torch.long)


def order(m):
    side=torch.randint(2,(len(m),),device=D).bool()
    return torch.where(side[:,None],m.flip(1),m)


def bag(pair):
    return (pair[:,:,None]==torch.arange(4,device=D)).float().sum(1)


def retain(z,ranks,disturbance,k,drift=DRIFT):
    return (z+drift*disturbance)*(ranks<k).float()


class Selectors(nn.Module):
    # Two disjoint networks. No weights or gradients cross between them.
    def __init__(self):
        super().__init__()
        def net(d):
            return nn.Sequential(nn.Linear(d,64),nn.SiLU(),nn.Linear(64,64),nn.SiLU(),
                                 nn.Linear(64,48),nn.SiLU(),nn.Linear(48,4))
        self.utility=net(17)
        self.association=net(13)

    def scores(self,x,memory,pairs):
        h=torch.cat((pm.flashes(x)*2-1,memory),1)
        return self.utility(torch.cat([h,bag(pairs)],1)),self.association(h)


@torch.no_grad()
def bank(z,book,risk):
    batches=[]
    for _ in range(16):
        n=32768
        x,t=pm.stimuli(n)
        lev=levels(n,'train')
        trace=private(z[x],lev)
        pair=order(reports(trace,book))
        # Independent decoy pair with identical public flashes and the same
        # unordered severity combination. No individual severity tag.
        unrelated=private(z[x],lev)
        negatives=order(reports(unrelated,book))
        # The focal copy is always row zero before shuffling the notes.
        # Neither that order nor its answer enters either selector's inputs.
        wrong=((trace[:,0].mean(-1)>0)!=t.bool()).float()
        prediction=risk[x[:,None],pair].float()
        cost=(prediction-wrong[:,None]).square()
        # Scaling depends only on candidate forecasts and is positive.
        # The sign of the useful action is unchanged. No ownership target.
        advantage=(cost[:,1]-cost[:,0])/(.025+(prediction[:,1]-prediction[:,0]).abs())
        batches.append((x,trace[:,0],pair,advantage,bag(pair),bag(negatives)))
    return tuple(torch.cat(b) for b in zip(*batches))


def train(z,book,risk,seed):
    torch.manual_seed(161000+seed)
    data=bank(z,book,risk)
    model=Selectors().to(D)
    opt=torch.optim.AdamW(model.parameters(),lr=.0035)
    n=1024
    options=torch.tensor([1,2,4,4,4,6,8],device=D)
    for i in range(STEPS):
        idx=torch.randint(len(data[0]),(n,),device=D)
        x,state,pair,adv,present,unrelated=[t[idx] for t in data]
        ranks=torch.rand_like(state).argsort(1)
        count=options[torch.randint(len(options),(n,1),device=D)]
        rem=retain(state,ranks,torch.randn_like(state),count)
        use,assoc=model.scores(x,rem,pair)
        left,right=use.gather(1,pair).unbind(1)
        reward=F.mse_loss(left-right,adv)
        # Positive score for either note of this episode. Both members get
        # identical treatment, including when their answers are different.
        contrast=(present*F.softplus(-assoc)+unrelated*F.softplus(assoc)).sum(1).mean()/4
        loss=reward+contrast
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if i==2300:opt.param_groups[0]['lr']=.0007
    return model.eval().requires_grad_(False)


def similarity(z,book):
    # Engineered baseline using only unsigned strength and dispersion.
    # Erased cells are exactly zero and left out of both statistics.
    n=(z!=0).sum(-1,keepdim=True).clamp_min(1)
    mean=z.sum(-1,keepdim=True)/n
    sd=(z.square().sum(-1,keepdim=True)/n-mean.square()).clamp_min(0).sqrt()
    return -(mean.abs()-book.mean(-1).abs()).square()-(sd-book.std(-1,unbiased=False)).square()


@torch.no_grad()
def evaluate(model,seed,z,book,risk,regime,out):
    torch.manual_seed(227000+seed)
    x,t=pm.stimuli(N)
    rank=torch.rand(N,2,H,device=D).argsort(-1)
    drift=torch.randn(N,2,H,device=D)
    lev=levels(N,regime)
    trace=private(z[x],lev)
    ans=(trace.mean(-1)>0).long()
    code=reports(trace,book)
    # Both recipients see exactly the same ordered display, selected by
    # an independent fair bit, and we verify the mirrored display too.
    route=torch.randint(2,(N,),device=D)
    pair=torch.where(route[:,None].bool(),code.flip(1),code)
    fresh=private(z[x],lev)
    row=torch.arange(N,device=D)
    def choose(rem,display):
        mem=rem.flatten(0,1)
        a=display.repeat_interleave(2,dim=0)
        b=x.repeat_interleave(2)
        use,assoc=model.scores(b,mem,a)
        sc=torch.stack([use,assoc,similarity(mem,book)])
        scores=sc.gather(2,a[None].expand(3,-1,-1))
        gaps=(scores[:,:,0]-scores[:,:,1]).reshape(3,N,2)
        return gaps
    memories=[retain(trace,rank,drift,4),retain(trace.flip(1),rank,drift,4),
              retain(fresh,rank,drift,4),torch.zeros_like(trace)]
    memories.extend(retain(trace,rank,drift,k) for k in [1,2,6,8])
    memories.append(trace)
    gaps=[]
    for memory in memories:
        gap=choose(memory,pair)
        assert torch.equal(gap,-choose(memory,pair.flip(1)))
        assert torch.all(gap[:,code[:,0]==code[:,1]]==0)
        gaps.append(gap)
    assert torch.equal(gaps[3][:,:,0],gaps[3][:,:,1])
    # -1 = left, 0 = indifferent, +1 = right. Do not record a fake
    # success when both symbols are identical.
    actions=-torch.stack(gaps).sign().to(torch.int8)
    data=dict(x=x,t=t,level=lev,answer=ans,code=code,route=route,pair=pair,
              actions=actions,risk=risk,book=book,trace=trace[:96],rem=memories[0][:96],
              alternate=memories[1][:96],ranks=rank[:96],drift=drift[:96],
              sample_gaps=torch.stack(gaps)[:,:,:96])
    save={k:(v.byte() if k in ('x','t','level','answer','code','route','pair','ranks') else v).cpu().numpy()
          for k,v in data.items()}
    np.savez_compressed(out/f'{regime}-{seed}.npz',**save)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,default=Path('ownership-results'))
    ap.add_argument('--source',type=Path,default=BASE/'private-results')
    ap.add_argument('--device',choices=['cpu','cuda'],default='cuda')
    ap.add_argument('--replay',action='store_true')
    args=ap.parse_args()
    setup(args.device)
    args.out.mkdir(exist_ok=True,parents=True)
    start=time.perf_counter()
    print(torch.__version__,torch.cuda.get_device_name() if D.type=='cuda' else 'cpu',flush=True)
    for seed in SEEDS:
        z,book,risk=archive(args.source,seed)
        origin=hashlib.sha256((args.source/f'recall-{seed}.pt').read_bytes()).hexdigest()
        path=args.out/f'select-{seed}.pt'
        if args.replay:
            ck=torch.load(path,map_location=D,weights_only=True)
            assert ck['source']==origin
            model=Selectors().to(D)
            model.load_state_dict(ck['model'])
            model.eval()
        else:
            model=train(z,book,risk,seed)
            torch.save(dict(seed=seed,source=origin,model=model.state_dict()),path)
        for key in REGIMES:evaluate(model,seed,z,book,risk,key,args.out)
        print(seed,'elapsed',round(time.perf_counter()-start,1),flush=True)
    if D.type=='cuda':print('Peak tensor MiB',round(torch.cuda.max_memory_allocated()/2**20,1))


if __name__=='__main__':
    main()

"""Two-bit reporting. Use --device cpu for a CPU fit."""
import argparse, time
from pathlib import Path
import torch
from torch import nn
import torch.nn.functional as F
import numpy as np

SEEDS=(11,22,33,44,55)
D=None
K=24
# Events for the reader are no clue, A against, A for, B against, B for.
MIX=(.20,.40,.40)
BITS=(1,2,4,8)
TASKS=('free','conf')
MODES=('prompt','neutral','hidden','visible')
def v(x):
    return torch.tensor(x,dtype=torch.float32,device=D)


def rand(*sizes):
    return torch.rand(*sizes,device=D)


def one(x,n):
    return (x[...,None]==torch.arange(n,device=D)).float()


def draw(n,test=False):
    if test:
        return .525+.05*torch.randint(10,(n,3),device=D)
    return .50+.05*torch.randint(11,(n,3),device=D)


def trials(rates,t):
    # Column 0 indicates that our provisional answer was correct.
    # The next two columns are raw votes in favor of that answer.
    hit=rand(len(rates),t,3)<rates[:,None,:]
    y,a,b=hit.unbind(2)
    return torch.stack((y,a==y,b==y),2).long()


def features(h):
    # Empirical frequency of the 8 raw triples, with no engineering of
    # reliability scores and no chronological information.
    index=4*h[:,:,0]+2*h[:,:,1]+h[:,:,2]
    return one(index,8).mean(1)*4-.5


def targets(t):
    y,a,b=t.unbind(-1)
    return y,2*a+y,2*b+y


def observed(t,mixture=MIX):
    vals=[one(g,k) for g,k in zip(targets(t),(2,4,4))]
    return torch.cat([w*z for w,z in zip(mixture,vals)],1).reshape(-1,5,2)


class Observer(nn.Module):
    def __init__(self):
        super().__init__()
        self.encode=nn.Sequential(nn.Linear(8,64),nn.SiLU(),nn.Linear(64,32),nn.Tanh())
        self.head=nn.Linear(32,10)

    def forecast(self,h,mixture=MIX):
        groups=self.head(h).split((2,4,4),1)
        return torch.cat([g.softmax(1)*w for g,w in zip(groups,mixture)],1).reshape(-1,5,2)


def train_observer(seed,steps=2600):
    torch.manual_seed(84000+seed)
    m=Observer().to(D)
    opt=torch.optim.AdamW(m.parameters(),lr=.005)
    for i in range(steps):
        a=trials(draw(1024),K+1)
        state=m.encode(features(a[:,:K]))
        groups=m.head(state).split((2,4,4),1)
        loss=sum(F.cross_entropy(g,y) for g,y in zip(groups,targets(a[:,K])))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if i==int(.78*steps):opt.param_groups[0]['lr']=.001
    return m.eval().requires_grad_(False)


def lookup(distribution):
    return distribution[...,1]/distribution.sum(-1).clamp_min(1.e-12)


def assign(prob,table):
    # Exact expected reader Brier cost for each candidate symbol.
    # Table rows are learned forecasts conditional on later evidence.
    penalty=torch.stack((table.square(),(1-table).square()),-1)
    cost=prob.flatten(1)@penalty.flatten(1).T
    return cost.min(-1)


def learn_code(prob,size,rounds=32):
    # Hard assignments. No symbol targets, usage floor or semantic ordering.
    n=len(prob)
    best=None
    for restart in range(4 if size<=4 else 2):
        table=lookup(prob[torch.randperm(n,device=D)[:size]])
        for _ in range(rounds):
            _,m=assign(prob,table)
            total=one(m,size).T@prob.flatten(1)
            total=total.view(size,5,2)
            table=torch.where(total.sum(-1)>1.e-8,lookup(total),table)
        risk=assign(prob,table).values.mean().item()
        if best is None or risk<best[0]:best=risk,table.clone()
    return best[1]


def bins(n,correct,k):
    # Optimal contiguous confidence bins for training-sample Brier error.
    # Discrete pre-report evidence consists of a win count from 0 to K.
    count=np.asarray(n,dtype=float)
    win=np.asarray(correct,dtype=float)
    N=np.r_[0.,np.cumsum(count)]
    W=np.r_[0.,np.cumsum(win)]
    size=len(n)
    k=min(k,size)
    dp=np.full((k+1,size+1),np.inf)
    prev=np.zeros_like(dp,dtype=int)
    dp[0,0]=0
    for t in range(1,k+1):
        for j in range(t,size+1):
            i=np.arange(t-1,j)
            a,b=N[j]-N[i],W[j]-W[i]
            costs=dp[t-1,i]+b-b*b/np.maximum(a,1)
            prev[t,j]=i[np.argmin(costs)]
            dp[t,j]=costs.min()
    out=np.zeros(size,dtype=int)
    j=size
    for t in range(k,0,-1):
        i=prev[t,j]
        out[i:j]=t-1
        j=i
    return torch.tensor(out,dtype=torch.long,device=D)


def messages(m,books,state,h):
    prob=m.forecast(state)
    count=h[:,:,0].sum(1)
    out={}
    for bit in BITS:
        out['free'+str(bit)]=assign(prob,books['free'+str(bit)]).indices
        out['conf'+str(bit)]=books['conf'+str(bit)][count]
    for name,mix in [('no_clue',(1.,0.,0.)),('only_A',(0.,1.,0.)),('only_B',(0.,0.,1.))]:
        out[name]=assign(m.forecast(state,mix),books[name]).indices
    out['blank']=torch.zeros_like(count)
    out['all_counts']=count
    return out


@torch.no_grad()
def setup_code(m):
    t=trials(draw(32768),K)
    s=m.encode(features(t))
    prob=m.forecast(s)
    books={}
    for bit in BITS:
        books['free'+str(bit)]=learn_code(prob,2**bit)
    for name,mix in [('no_clue',(1.,0.,0.)),('only_A',(0.,1.,0.)),('only_B',(0.,0.,1.))]:
        books[name]=learn_code(m.forecast(s,mix),4)
    # Fit the confidence-only comparator on a separate sample.
    n=torch.zeros(K+1,device=D)
    win=n.clone()
    for _ in range(8):
        t=trials(draw(32768),K+1)
        x=one(t[:,:K,0].sum(1),K+1)
        n+=x.sum(0)
        win+=x.T@t[:,K,0].float()
    for bit in BITS:
        books['conf'+str(bit)]=bins(n.cpu().numpy(),win.cpu().numpy(),2**bit)
    # Fresh cases for the categorical readers. Use exactly the same samples
    # for every code. Only observed future outcomes enter the table fits.
    sums={}
    for _ in range(24):
        t=trials(draw(32768),K+1)
        h=t[:,:K]
        state=m.encode(features(h))
        codes=messages(m,books,state,h)
        joint=observed(t[:,K],(1.,1.,1.)).flatten(1)
        for name,u in codes.items():
            size={'blank':1,'all_counts':K+1}.get(name,len(books[name]) if name in books else 4)
            if name.startswith('conf'):size=min(K+1,2**int(name[-1]))
            # A single histogram suffices to train all reader responses.
            sums[name]=sums.get(name,0)+(one(u,size).T@joint).reshape(size,5,2)
    readers={name:lookup(val+1) for name,val in sums.items()}
    return books,readers


class Live(nn.Module):
    # No report metadata reaches the later readout. An executed action
    # can alter the recurrent state even when the external record is hidden.
    def __init__(self):
        super().__init__()
        self.cell=nn.GRUCell(7,32)
        self.decode=nn.Sequential(nn.Linear(36,48),nn.SiLU(),nn.Linear(48,5))

    def produce(self,h,task,action):
        event=torch.cat((one(task,3),one(action,4)),1)
        h=self.cell(event,h)
        return self.cell(torch.zeros_like(event),h)

    def read(self,h,token):
        return self.decode(torch.cat((h,one(token,4)),1)).sigmoid()


def train_live(m,books,seed,steps=2400):
    torch.manual_seed(86000+seed)
    net=Live().to(D)
    opt=torch.optim.AdamW(net.parameters(),lr=.004)
    n=1024
    for i in range(steps):
        with torch.no_grad():
            t=trials(draw(n),K+1)
            h=t[:,:K]
            state=m.encode(features(h))
            f=assign(m.forecast(state),books['free2']).indices
            c=books['conf2'][h[:,:,0].sum(1)]
            branch=torch.randint(9,(n,),device=D)
            # 0 is silent. The other eight represent the 2x4 factorial.
            task=(branch>0).long()+(branch>4).long()
            mode=(branch-1)%4
            token=torch.where(task==1,f,c)
            neutral=torch.where(task==1,f.roll(1),c.roll(1))
            written=torch.where(mode==1,neutral,token)
            written=torch.where((mode==0)|(task==0),-1,written)
            external=torch.where((mode==3)&(task>0),token,-1)
            joint=observed(t[:,K])
        out=net.read(net.produce(state,task,written),external)
        loss=(joint[:,:,0]*out.square()+joint[:,:,1]*(1-out).square()).sum(1).mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if i==int(.78*steps):opt.param_groups[0]['lr']=.0008
    return net.eval().requires_grad_(False)

@torch.no_grad()
def evaluate(m,books,readers,net,seed,out):
    torch.manual_seed(89000+seed)
    n,pairs=16384,4096
    main=draw(n,True)
    h=trials(main,K)
    # Matched diagnostic, same leading choice and same correctness history.
    r=v([.75,.975,.525]).expand(pairs,3)
    h1=trials(r,K)
    h2=h1[:,:,[0,2,1]]
    h=torch.cat((h,h1,h2))
    values=torch.cat((main,r,r[:,[0,2,1]]))
    state=m.encode(features(h))
    codes=messages(m,books,state,h)
    cache={'history':h.byte(),'rates':values,'intact':lookup(m.forecast(state)),
           'book':books['free2'],'confbin':books['conf2'].byte()}
    for name,z in codes.items():
        cache['id_'+name]=z.byte()
        cache['tab_'+name]=readers[name]
    assert torch.equal(codes['conf2'][n:n+pairs],codes['conf2'][n+pairs:])
    task=torch.zeros(len(state),device=D,dtype=torch.long)
    blank=task-1
    silent=net.produce(state,task,blank)
    cache['delay']=net.read(silent,blank)
    for j,name in enumerate(TASKS,1):
        token=codes[name+'2']
        # Passive logging copies a token but sends nothing to the GRU.
        logged=token.clone()
        assert torch.equal(cache['delay'],net.read(net.produce(state,task,blank),blank))
        prompt=task+j
        cache[name+'_prompt']=net.read(net.produce(state,prompt,blank),blank)
        post=net.produce(state,prompt,logged)
        cache[name+'_hidden']=net.read(post,blank)
        cache[name+'_visible']=net.read(post,logged)
        # Every possible action is replayed behind the same prompt.
        all_tokens=torch.stack([net.read(net.produce(state,prompt,task+u),blank) for u in range(4)],1)
        assert torch.allclose(all_tokens[torch.arange(len(state),device=D),token],cache[name+'_hidden'],atol=1.e-6)
        cache[name+'_forced']=all_tokens
    np.savez_compressed(out/f'cases-{seed}.npz',**{k:a.cpu().numpy() for k,a in cache.items()})
    print(seed,'usage',torch.bincount(codes['free2'][:n],minlength=4).cpu().tolist(),
          'reader',readers['free2'].cpu().numpy().round(3).tolist(),flush=True)


def main():
    global D
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--device',default='cuda',choices=['cuda','cpu'])
    ap.add_argument('--out',type=Path,default=Path('reporting-results'))
    ap.add_argument('--replay',action='store_true')
    args=ap.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(2)
    D=torch.device(args.device)
    start=time.perf_counter()
    print(torch.__version__,torch.cuda.get_device_name() if args.device=='cuda' else 'CPU',flush=True)
    for seed in SEEDS:
        file=args.out/f'writer-{seed}.pt'
        if args.replay:
            cp=torch.load(file,map_location=D,weights_only=True)
            m=Observer().to(D)
            m.load_state_dict(cp['observer'])
            net=Live().to(D)
            net.load_state_dict(cp['live'])
            books,readers=cp['books'],cp['readers']
            m.eval()
            net.eval()
        else:
            m=train_observer(seed)
            books,readers=setup_code(m)
            net=train_live(m,books,seed)
            torch.save(dict(observer=m.state_dict(),books=books,readers=readers,
                            live=net.state_dict(),seed=seed),file)
        evaluate(m,books,readers,net,seed,args.out)
        print('Elapsed',round(time.perf_counter()-start,1),flush=True)
    if args.device=='cuda':print('Peak tensor MiB',round(torch.cuda.max_memory_allocated()/2**20,1))


if __name__=='__main__':
    main()

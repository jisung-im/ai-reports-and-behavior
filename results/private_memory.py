"""Shared experience, private delay noise, sealed answers and two-bit reports.
All summary scoring is separate.
"""
import argparse
import time
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

SEEDS=(11,22,33,44,55,66,77,88)
N=131072
H=8
LEVELS=(.28,1.55,1.05)
CAL=16384
D=None


def flashes(x):
    return ((x[...,None] >> torch.arange(4,-1,-1,device=D)) & 1).float()


def stimuli(n):
    truth=torch.randint(2,(n,),device=D)
    same=torch.rand(n,5,device=D)<.75
    bits=(same==truth[:,None].bool()).long()
    return (bits*torch.tensor([16,8,4,2,1],device=D)).sum(-1),truth


class Recall(nn.Module):
    def __init__(self):
        super().__init__()
        self.gru=nn.GRU(1,16,batch_first=True)
        self.project=nn.Linear(16,H)
    def forward(self,x):
        # A color reversal reverses the clean memory.
        a=(2*x-1).unsqueeze(-1)
        h=self.gru(torch.cat([a,-a]))[1][0]
        plus,minus=self.project(h).tanh().chunk(2)
        return .5*(plus-minus)


def fit_recall(seed):
    torch.manual_seed(11000+seed)
    x,y=stimuli(65536)
    one=(x[:,None]==torch.arange(32,device=D)).float()
    n=one.sum(0)
    rate=(one.T@y.float()+1)/(n+2)
    public=flashes(torch.arange(32,device=D))
    net=Recall().to(D)
    opt=torch.optim.AdamW(net.parameters(),lr=.012)
    # Only the task learner gets lamp targets. No reports yet exist.
    for i in range(550):
        logits=4*net(public).mean(-1)
        loss=(n*F.binary_cross_entropy_with_logits(logits,rate,reduction='none')).sum()/n.sum()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if i==400:opt.param_groups[0]['lr']=.002
    return net.eval().requires_grad_(False)


def folded(z):
    # Quotient by global sign and permutation, without passing a decision,
    # a pre-noise reference, the public clues, an identity or a flag.
    a=z.sort(-1).values
    return torch.stack((a,-a.flip(-1)),-2)


def closest(views,book):
    # Exact reflected squared distances. Folding makes the symbol
    # invariant under sign reversal, even at ties among prototypes.
    values=((views.unsqueeze(-2)-book)**2).sum(-1)
    best,side=values.min(-2)
    loss,code=best.min(-1)
    return loss,code,side.gather(-1,code[:,None]).squeeze(-1)


def report(z,book):
    return closest(folded(z),book)[1]


def fit_writer(z):
    # No outcome or impairment information is used to fit the four centers.
    views=folded(z)
    best=None
    row=torch.arange(len(z),device=D)
    for _ in range(5):
        book=views[torch.randperm(len(z),device=D)[:4],0]
        for _ in range(32):
            _,code,side=closest(views,book)
            y=views[row,side]
            membership=(code[:,None]==torch.arange(4,device=D)).float()
            mass=membership.sum(0)
            new=membership.T@y/mass[:,None].clamp_min(1)
            book=torch.where((mass>0)[:,None],new,book)
        cost=closest(views,book)[0].mean().item()
        if best is None or cost<best[0]:
            best=cost,book.clone()
    return best[1]


def fit_reader_stats(traces,book):
    # Disjoint, balanced calibration for each exact public sequence.
    # These tables belong only to the external reader and diagnostics.
    result=[]
    for sigma in LEVELS:
        counts=torch.zeros(32,4,2,device=D)
        for _ in range(CAL//2048):
            z=traces[:,None,:]+sigma*torch.randn(32,2048,H,device=D)
            ans=(z.mean(-1)>0).long()
            code=report(z.reshape(-1,H),book).view_as(ans)
            key=2*code+ans
            counts+=(key[:,:,None]==torch.arange(8,device=D)).float().sum(1).view(32,4,2)
        result.append(counts.int())
    return torch.stack(result)


def trial(x,y,traces,noise,idx,book,route,blind=False):
    n=len(x)
    pre=traces[x]
    z=pre[:,None]+torch.tensor(LEVELS,device=D)[idx][:,:,None]*noise
    # Both decisions are sealed before either author produces a symbol.
    answer=(z.mean(-1)>0).long()
    source=pre[:,None].expand(-1,2,-1) if blind else z
    code=report(source.reshape(-1,H),book).reshape(n,2)
    incoming=torch.where(route[:,None].bool(),code.flip(1),code)
    # No route or author metadata is passed with the incoming symbols.
    arr=torch.cat([x[:,None],y[:,None],idx,answer,code,route[:,None],incoming],1)
    return arr.byte().cpu().numpy(),z[:128].cpu().numpy()


@torch.no_grad()
def simulate(net,seed,out,existing=None):
    public=flashes(torch.arange(32,device=D))
    traces=net(public)
    assert torch.allclose(traces,-traces.flip(0),atol=1.e-6)
    if existing is None:
        torch.manual_seed(21000+seed)
        stim,_=stimuli(65536)
        noise_scale=torch.where(torch.rand(len(stim),1,device=D)<.5,LEVELS[0],LEVELS[1])
        z=traces[stim]+noise_scale*torch.randn(len(stim),H,device=D)
        book=fit_writer(z)
        torch.manual_seed(31000+seed)
        stats=fit_reader_stats(traces,book)
        torch.save(dict(seed=seed,recall=net.state_dict(),book=book,calibration=stats),
                   out/f'recall-{seed}.pt')
    else:
        book,stats=existing['book'],existing['calibration']
    torch.manual_seed(41000+seed)
    x,y=stimuli(N)
    # Balanced route and assignment, randomized independently of evidence.
    assignment=torch.randperm(N,device=D)%2
    idx=torch.stack([assignment,1-assignment],1)
    route=torch.randperm(N,device=D)%2
    noise=torch.randn(N,2,H,device=D)
    result={'seed':seed,'trace':traces.cpu().numpy(),'codebook':book.cpu().numpy(),
            'calibration':stats.cpu().numpy(),'sigmas':np.array(LEVELS)}
    for key,q,t,blind in [
        ('primary',idx,noise,False),
        ('equal',torch.ones_like(idx),noise,False),
        ('novel',torch.full_like(idx,2),noise,False),
        ('shared',idx[:,0:1].expand(-1,2),noise[:,0:1].expand(-1,2,-1),False),
        ('unreadable',idx,noise,True)]:
        result[key],sample=trial(x,y,traces,t,q,book,route,blind)
        if key=='primary':
            result['sample']=sample
            test=sample.reshape(-1,H)
            z=torch.from_numpy(test).to(D)
            assert torch.equal(report(z,book),report(-z.flip(1),book))
    assert np.array_equal(result['shared'][:,4],result['shared'][:,5])
    assert np.array_equal(result['shared'][:,6],result['shared'][:,7])
    assert np.array_equal(result['unreadable'][:,6],result['unreadable'][:,7])
    np.savez_compressed(out/f'trials-{seed}.npz',**result)


def main():
    global D
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument('--out',type=Path,default=Path('private-results'))
    arg.add_argument('--device',choices=['cuda','cpu'],default='cuda')
    arg.add_argument('--replay',action='store_true')
    arg.add_argument('--seed',type=int,choices=SEEDS,help='Run one seed for a replication check')
    args=arg.parse_args()
    D=torch.device(args.device)
    torch.set_num_threads(2)
    args.out.mkdir(parents=True,exist_ok=True)
    t=time.perf_counter()
    print(torch.__version__,torch.cuda.get_device_name() if D.type=='cuda' else 'CPU',flush=True)
    for seed in ((args.seed,) if args.seed is not None else SEEDS):
        if args.replay:
            saved=torch.load(args.out/f'recall-{seed}.pt',map_location=D,weights_only=True)
            net=Recall().to(D)
            net.load_state_dict(saved['recall'])
            simulate(net.eval(),seed,args.out,saved)
        else:
            net=fit_recall(seed)
            simulate(net,seed,args.out)
        print(seed,'elapsed',round(time.perf_counter()-t,1),flush=True)
    if D.type=='cuda':print('Peak tensor MiB',round(torch.cuda.max_memory_allocated()/2**20,1))


if __name__=='__main__':
    main()

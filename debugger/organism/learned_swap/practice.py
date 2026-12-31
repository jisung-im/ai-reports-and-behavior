"""CPU-only development and shared fitting code."""
from pathlib import Path
from copy import deepcopy
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
import joint as j
from joint import torch,np,tensor,join,ALL,FIRST,REST,digest,world,Agent


def tables(seed,w,story):
    base=story=="base"
    rng=np.random.default_rng(seed+8110000+1000*int(base))
    return [(tensor(j.receipt(w,story,REST if base else ALL)),160),
            (tensor(j.markers(w,REST if base else ALL)),64),
            (tensor(join(j.identity(ALL),j.tasks(ALL))),64),
            (tensor(j.demonstrations(rng,ALL if base else REST)),224)]


def draw(rng,length,steps,n,ordered):
    if not ordered:
        return torch.from_numpy(rng.integers(length,size=(steps,n)))
    # Exactly balance every focal event, badge mapping and physical answer over training.
    repeat,rest=divmod(steps*n,length)
    assert repeat>0 and rest==0
    return torch.from_numpy(np.concatenate([rng.permutation(length) for _ in range(repeat)]).reshape(steps,n))


def fit(agent,streams,offset,steps,lr,stream=0,bank_scale=1.):
    model=deepcopy(agent).train().requires_grad_(True)
    core=[v for k,v in model.named_parameters() if k!="bank"]
    opt=torch.optim.AdamW([dict(params=[model.bank],lr=bank_scale*lr),dict(params=core,lr=lr)],
                          weight_decay=.001)
    r=np.random.default_rng(offset)
    order=np.random.default_rng(offset+106000+50100*stream)
    batches=[(tab,draw(order if num==0 else r,len(tab[0]),steps,count,num<2)) for num,(tab,count) in enumerate(streams)]
    assert sum(q.shape[1] for tab,q in batches)==512
    losses=[]
    halves=[]
    for i in range(steps):
        x,y,n=[torch.cat([z[k].index_select(0,p[i]) for z,p in batches]) for k in range(3)]
        z=model(x)
        mask=torch.stack([n<1,n<2,n<3],-1)
        log=z.masked_fill(mask,-1.e6).log_softmax(-1)
        loss=-(y*log).sum(-1).mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        if i%(max(1,steps//4))==0 or i==steps-1:
            losses.append([i+1,float(loss.detach())])
            halves.append([float(model.bank.grad.norm()),float(model.input.weight.grad.norm())])
    assert all(a>0 and b>0 for a,b in halves)
    assert not torch.cuda.is_initialized()
    return model.eval().requires_grad_(False),dict(loss=losses,grad=halves)


def start(seed,width,steps,lr):
    net=Agent(seed,width)
    return fit(net,tables(seed,world(seed),"base"),seed+6700000,steps,lr)


def branch(base,seed,history,steps,lr,stream=0,bank_scale=1.):
    return fit(base,tables(seed,world(seed),history),seed+6800000,steps,lr,stream,bank_scale)

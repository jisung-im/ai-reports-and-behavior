"""Exploratory report production test with no action feedback.
Fit on the same observer. The message is emitted from a recurrent state,
but the later readout receives only that state, never the emitted symbol.
"""
import time,argparse
from pathlib import Path
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
import reporting as r

PROMPTS=('delay','free','confidence','copy','sham')
WIDTHS=(32,4)
WEIGHTS=(.03,0.)


class Form(nn.Module):
    def __init__(self,width):
        super().__init__()
        self.start=nn.Linear(32,width)
        self.cell=nn.GRUCell(9,width)
        self.emit=nn.Linear(width,4)
        self.predict=nn.Sequential(nn.Linear(width,48),nn.SiLU(),nn.Linear(48,5))

    def forward(self,pre,condition,tag):
        inp=torch.cat((r.one(condition,5),r.one(tag,4)),1)
        memory=self.cell(inp,self.start(pre).tanh())
        logits=self.emit(memory)
        prob=self.predict(memory).sigmoid()
        return logits,prob


@torch.no_grad()
def record(model,books,h):
    z=model.encode(r.features(h))
    token=r.assign(model.forecast(z),books['free2']).indices
    conf=books['conf2'][h[:,:,0].sum(1)]
    return z,token,conf,model.forecast(z)


def train(seed,width,weight,bank):
    # The zero-weight model uses identical data, prompts, tags and initialization.
    torch.manual_seed(94100+seed)
    model=Form(width).to(r.D)
    opt=torch.optim.AdamW(model.parameters(),lr=.006)
    n=1024
    for i in range(1900):
        idx=torch.randint(len(bank[0]),(n,),device=r.D)
        state,token,conf,joint=[x[idx] for x in bank]
        cond=torch.randint(5,(n,),device=r.D)
        tag=torch.randint(4,(n,),device=r.D)
        target=torch.where(cond==1,token,torch.where(cond==2,conf,tag))
        goals=(cond>0)&(cond<4)
        out,prob=model(state,cond,tag)
        # Distillation of the original agent's future prediction reduces
        # noise. All report targets are from the already trained writers.
        error=(joint[:,:,0]*prob.square()+joint[:,:,1]*(1-prob).square()).sum(1)
        production=F.cross_entropy(out,target,reduction='none')*goals
        loss=(error+weight*production).mean()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        if i==1500:opt.param_groups[0]['lr']=.001
    return model.eval()


@torch.no_grad()
def test(net,z,tag):
    rows,emits=[],[]
    for i in range(5):
        condition=torch.full_like(tag,i)
        logits,y=net(z,condition,tag)
        rows.append(y)
        emits.append(logits.argmax(1))
    return torch.stack(rows),torch.stack(emits)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,default=Path('reporting-results'))
    ap.add_argument('--device',choices=['cpu','cuda'],default='cuda')
    args=ap.parse_args()
    r.D=torch.device(args.device)
    torch.set_num_threads(2)
    start=time.perf_counter()
    for seed in r.SEEDS:
        cp=torch.load(args.out/f'writer-{seed}.pt',map_location=r.D,weights_only=True)
        obs=r.Observer().to(r.D)
        obs.load_state_dict(cp['observer'])
        obs.eval()
        torch.manual_seed(92100+seed)
        bank=record(obs,cp['books'],r.trials(r.draw(65536),r.K))
        with np.load(args.out/f'cases-{seed}.npz') as raw:
            history=torch.tensor(raw['history'][:16384],device=r.D,dtype=torch.long)
            z,token,conf,_=record(obs,cp['books'],history)
            assert np.array_equal(raw['id_free2'][:16384],token.cpu().numpy())
            assert np.array_equal(raw['id_conf2'][:16384],conf.cpu().numpy())
        tag=torch.randint(4,(len(z),),device=r.D)
        data={'tag':tag.cpu().numpy().astype('uint8')}
        saves={}
        for width in WIDTHS:
            for weight in WEIGHTS:
                key=('required' if weight else 'control')+str(width)
                model=train(seed,width,weight,bank)
                pred,emits=test(model,z,tag)
                data[key]=pred.cpu().numpy()
                data[key+'_emit']=emits.cpu().numpy().astype('uint8')
                saves[key]=model.state_dict()
        torch.save(saves,args.out/f'formation-{seed}.pt')
        np.savez_compressed(args.out/f'formation-{seed}.npz',**data)
        print('Completed',seed,round(time.perf_counter()-start,1),flush=True)


if __name__=='__main__':
    main()

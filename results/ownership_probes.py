"""Exploratory feature tests after the primary run. No training."""
import argparse, hashlib, csv
from pathlib import Path
import numpy as np
import torch
import ownership as o


@torch.no_grad()
def probe(seed,source,out):
    z,book,_=o.archive(source,seed)
    ck=torch.load(out/f'select-{seed}.pt',map_location=o.D,weights_only=True)
    assert ck['seed']==seed and ck['source']==hashlib.sha256((source/f'recall-{seed}.pt').read_bytes()).hexdigest()
    model=o.Selectors().to(o.D)
    model.load_state_dict(ck['model'])
    model.eval()
    torch.manual_seed(227000+seed)
    n=o.N
    x,t=o.pm.stimuli(n)
    rank=torch.rand(n,2,o.H,device=o.D).argsort(-1)
    drift=torch.randn(n,2,o.H,device=o.D)
    lev=o.levels(n,'equal')
    trace=o.private(z[x],lev)
    code=o.reports(trace,book)
    route=torch.randint(2,(n,),device=o.D)
    display=torch.where(route[:,None].bool(),code.flip(1),code)
    rem=o.retain(trace,rank,drift,4)
    with np.load(out/f'equal-{seed}.npz') as d:
        for name,v in [('x',x),('t',t),('pair',display),('code',code),('route',route),('rem',rem[:96])]:
            assert np.array_equal(v.cpu().numpy(),d[name]),name
        original=d['actions'][0].copy()
    for alt in (trace.roll(3,-1),-trace):
        assert torch.equal(o.reports(alt,book),code)
    pair=display.repeat_interleave(2,dim=0)
    def action(v,b):
        u,a=model.scores(b.repeat_interleave(2),v.flatten(0,1),pair)
        vals=torch.stack([u,a,o.similarity(v.flatten(0,1),book)])
        l,r=vals.gather(2,pair[None].expand(3,-1,-1)).unbind(2)
        return (r-l).sign().reshape(3,n,2).cpu().numpy().astype(np.int8)
    assert np.array_equal(action(rem,x),original)
    valid=(code[:,0]!=code[:,1]).cpu().numpy()
    slot=(2*route.cpu().numpy()[:,None]-1)*np.array([[1,-1]])
    acc=(1+original*slot[None])/2
    a=original[:,valid].astype(float)
    reflected=(rem.sum(-1,keepdim=True)/2-rem)*(rank<4)
    trials=[('original',rem,x),('rotate_cells',rem.roll(3,-1),x),
            ('reverse_sign',-rem,x),('reverse_both',-rem,31-x),
            ('reflect_about_mean',reflected,x)]
    records=[]
    changes={}
    for name,v,b in trials:
        act=action(v,b)
        changes[name]=act
        y=act[:,valid].astype(float)
        for i,method in enumerate(o.METHODS):
            records.append(dict(seed=seed,method=method,variant=name,n_pairs=int(valid.sum()),
                        accuracy=((1+slot[valid]*y[i])/2).mean(),
                        changed=(a[i]!=y[i]).mean(),
                        agreement_with_original_rule=(a[2]==y[i]).mean(),
                        accuracy_when_rule_wrong=(((1+slot[valid]*y[i])/2)[acc[2,valid]==0]).mean()))
    np.savez_compressed(out/f'probes-{seed}.npz',**changes)
    return records


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,default=o.BASE/'ownership-results')
    ap.add_argument('--source',type=Path,default=o.BASE/'private-results')
    ap.add_argument('--device',choices=['cuda','cpu'],default='cuda')
    args=ap.parse_args()
    o.setup(args.device)
    records=[]
    for seed in o.SEEDS:records.extend(probe(seed,args.source,args.out))
    with (args.out/'features.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    for name in dict.fromkeys(r['variant'] for r in records):
        for method in o.METHODS:
            rows=[r for r in records if r['method']==method and r['variant']==name]
            print(name,method,*[round(np.mean([v[k] for v in rows]),5) for k in list(rows[0])[4:]])


if __name__=='__main__':main()

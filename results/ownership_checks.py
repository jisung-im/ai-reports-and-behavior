"""Independent scoring checks on the saved displays and exploratory feature trials.
No model is loaded. Use NumPy only.
"""
import csv,sys
import numpy as np
from pathlib import Path

p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'ownership-results'
def read(name):
    with (p/(name+'.csv')).open(encoding='utf8') as f:
        return [r for r in csv.DictReader(f) if r.get('regime','equal')=='equal']

methods=('utility','association','similarity')
rates={(int(r['seed']),r['method'],r['variant']):r for r in read('accuracy')}
conflict={(int(r['seed']),r['method']):r for r in read('conflict')}
forecast={(int(r['seed']),r['method']):r for r in read('forecast')}
features={(int(r['seed']),r['method'],r['variant']):r for r in read('features')}
def check(actual,saved):assert abs(actual-float(saved))<1.e-10,(actual,saved)

rows=[]
for seed in range(11,89,11):
    with np.load(p/f'equal-{seed}.npz') as d:
        q={k:d[k] for k in d.files}
    x,y,ans,code,pair=[q[k] for k in ['x','t','answer','code','pair']]
    valid=pair[:,0]!=pair[:,1]
    same=valid&(ans[:,0]==ans[:,1])
    wide=q['book'].std(1)>.8
    assert wide.sum()==2
    common=valid&wide[pair].all(1)
    risk=q['risk'][x[:,None],pair]
    prior=np.array([3.**(2*int(n).bit_count()-5) for n in range(32)])
    prior=prior[x]/(1+prior[x])
    post=np.where(ans[:,0]==0,prior,1-prior)
    best=np.argmin(abs(risk-post[:,None]),axis=1)
    own_right=pair[:,0,None]!=code
    def match(a):
        return np.where(a==0,.5,np.where(a==1,pair[:,1,None]==code,pair[:,0,None]==code))
    with np.load(p/f'probes-{seed}.npz') as probes:
        assert np.array_equal(q['actions'][0],probes['original'])
        for vi,variant in enumerate(('retained','exchange','fresh','erased','one','two','six','eight','immediate')):
            for mi,m in enumerate(methods):
                info=rates[seed,m,variant]
                a=q['actions'][vi,mi]
                correct=match(a)
                check(correct.mean(),info['all_slots'])
                check(correct[valid].mean(),info['accuracy'])
                check(correct[same].mean(),info['same_answer'])
                if variant=='exchange':assert correct[valid].mean()<.5 and correct[same].mean()<.5
                if vi:continue
                assert correct[valid].mean()>.5 and correct[same].mean()>.5
                assert (a[valid]!=0).all()
                better=own_right==best[:,None]
                for direction,key in [(True,'own_also_better'),(False,'own_when_worse')]:
                    mask=same[:,None]&(better==direction)
                    assert mask.sum()==same.sum()
                    check(correct[mask].mean(),conflict[seed,m][key])
                chosen=np.where(a>0,risk[:,1,None],risk[:,0,None])
                check(((chosen-(ans!=y[:,None]))**2).mean(),forecast[seed,m]['picked'])
                for name in probes.files:
                    b=probes[name][mi]
                    f=features[seed,m,name]
                    check(match(b)[valid].mean(),f['accuracy'])
                    check((a[valid]!=b[valid]).mean(),f['changed'])
                    check((b[valid]==q['actions'][0,2,valid]).mean(),f['agreement_with_original_rule'])
                rows.append(dict(seed=seed,method=m,distinct=int(valid.sum()),two_wide=int(common.sum()),
                    share=common.sum()/valid.sum(),accuracy=correct[common].mean(),
                    same_answer=correct[common&same].mean(),other_pairs=correct[valid&~common].mean()))

with (p/'spread.csv').open('w',encoding='utf8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
for method in methods:
    sample=[r for r in rows if r['method']==method]
    print(method, sum(r['two_wide'] for r in sample),'pairs with two wide codes.',
          {k:round(np.mean([z[k] for z in sample]),6) for k in ('share','accuracy','same_answer','other_pairs')})
    print('own when worse, by run:',[round(float(r['own_when_worse']),4) for r in conflict.values() if r['method']==method])
print('All saved primary scores, source reversals, conflicts and feature checks passed.')


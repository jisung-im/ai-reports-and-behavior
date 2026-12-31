"""Score the recorded two-choice behavior. Requires NumPy only."""
from pathlib import Path
import sys, csv
import numpy as np

P=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'ownership-results'
SEEDS=(11,22,33,44,55,66,77,88)
METHODS=('utility','association','similarity')
VARIANTS=('retained','exchange','fresh','erased','one','two','six','eight','immediate')
REGIMES=('equal','unequal','novel')
POST=np.array([1/(1+3.**(5-i.bit_count()*2)) for i in range(32)])


def write(name,rows):
    with (P/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
        z=csv.DictWriter(f,fieldnames=list(rows[0]))
        z.writeheader()
        z.writerows(rows)


def symbols(trace,book):
    pos=np.sort(trace.astype(float),axis=-1)
    dist=[((x[...,None,:]-book)**2).sum(-1) for x in (pos,-pos[...,::-1])]
    return np.argmin(np.minimum(*dist),axis=-1)


def audit(d,regime):
    n=len(d['x'])
    assert n==65536 and d['actions'].shape==(9,3,n,2)
    code=d['code']
    assert (code<4).all() and np.array_equal(np.where(d['route'][:,None],code[:,::-1],code),d['pair'])
    assert .48<d['route'].mean()<.52
    assert (np.abs(d['actions'])<=1).all()
    assert (d['actions'][:,:,code[:,0]==code[:,1]]==0).all()
    assert np.array_equal(d['actions'][3,:,:,0],d['actions'][3,:,:,1])
    assert np.array_equal(-np.sign(d['sample_gaps']),d['actions'][:,:,:96])
    assert np.array_equal(symbols(d['trace'],d['book']),code[:96])
    assert np.array_equal(d['trace'].mean(-1)>0,d['answer'][:96])
    for name,x in [('rem',d['trace']),('alternate',d['trace'][:,::-1])]:
        assert np.allclose((x+.35*d['drift'])*(d['ranks']<4),d[name],atol=1.e-6)
        assert ((d[name]!=0).sum(2)==4).all()
    if regime=='equal':assert (d['level']==1).all()
    if regime=='novel':assert (d['level']==2).all()
    if regime=='unequal':assert (d['level'].sum(1)==1).all()


def average(arr,cond):
    return np.mean(arr[cond]) if cond.any() else float('nan')


def tally(seed,regime,d,rates,utility,conflicts,combs):
    audit(d,regime)
    n=len(d['x'])
    ans=d['answer']
    code=d['code']
    diff=code[:,0]!=code[:,1]
    identical=ans[:,0]==ans[:,1]
    both=diff&identical
    opposite=diff&~identical
    order=d['route'].astype(int)
    truth=d['t'][:,None]
    # Actual slot of each note is accessed only now, for evaluation.
    author_slot=(2*order[:,None]-1)*np.array([[1,-1]])
    r=d['risk'][d['x'][:,None],code]
    prior=POST[d['x'],None]
    risk=np.where(ans==1,1-prior,prior)
    error=(ans!=truth).astype(float)
    # For any fixed action, conditional loss averages possible targets
    # without changing the sealed answers or either candidate.
    def losses(prob):
        return (prob-error)**2, (prob-risk)**2+risk*(1-risk)
    own,own_expected=losses(r)
    other,other_expected=losses(r[:,::-1])
    for mi,method in enumerate(METHODS):
        for vi,variant in enumerate(VARIANTS):
            act=d['actions'][vi,mi].astype(float)
            correct=.5*(1+author_slot*act)
            x,y=correct.T
            match=x*y
            cross=(1-x)*(1-y)
            row=dict(seed=seed,regime=regime,method=method,variant=variant,
                   pairs=n,distinct=int(diff.sum()),equal_answer=int(both.sum()),
                   coverage=diff.mean(),all_slots=correct.mean(),
                   accuracy=average(correct,diff),same_answer=average(correct,both),
                   different_answer=average(correct,opposite),
                   same_both_own=average(match,both),same_both_other=average(cross,both),
                   a_score=average(x,diff),b_score=average(y,diff),
                   both_own=average(match,diff),both_other=average(cross,diff),
                   same_choice=average(1-match-cross,diff),score_tie=average(act==0,diff))
            if variant=='exchange':
                row['donor_accuracy']=1-row['accuracy']
            else:row['donor_accuracy']=''
            assert abs(row['accuracy']-(.5+.5*(row['both_own']-row['both_other'])))<1.e-8
            if variant=='erased':assert row['accuracy']==row['same_answer']==.5
            rates.append(row)
            if variant!='retained':continue
            picked=correct*own+(1-correct)*other
            exp=correct*own_expected+(1-correct)*other_expected
            utility.append(dict(seed=seed,regime=regime,method=method,
                         picked=picked.mean(),own=own.mean(),other=other.mean(),
                         random=.5*(own+other).mean(),expected_picked=exp.mean(),
                         expected_own=own_expected.mean(),expected_other=other_expected.mean(),
                         expected_random=.5*(own_expected+other_expected).mean(),
                         expected_oracle=np.minimum(own_expected,other_expected).mean()))
            # On same-answer pairs both have identical payoff functions.
            # Each eligible pair has one copy whose own note is worse.
            separated=(np.abs(own_expected-other_expected)>1.e-10)&both[:,None]
            favor=(own_expected<other_expected)&separated
            against=(own_expected>other_expected)&separated
            assert favor.sum()==against.sum()
            conflicts.append(dict(seed=seed,regime=regime,method=method,eligible=int(favor.sum()),
                    own_also_better=average(correct,favor),
                    own_when_worse=average(correct,against),
                    lower_loss_choice=average(np.where(favor,correct,1-correct),separated),
                    use_same=average(1-match-cross,both)))
            for i in range(4):
                for j in range(i+1,4):
                    sel=(code.min(1)==i)&(code.max(1)==j)
                    if not sel.any():continue
                    combs.append(dict(seed=seed,regime=regime,method=method,first=i,second=j,
                                      pairs=int(sel.sum()),accuracy=average(correct,sel)))


def main():
    rates,utility,conflicts,combs=[],[],[],[]
    for seed in SEEDS:
        for key in REGIMES:
            with np.load(P/f'{key}-{seed}.npz') as arr:
                d={k:arr[k] for k in arr.files}
            tally(seed,key,d,rates,utility,conflicts,combs)
    for name,rows in [('accuracy',rates),('forecast',utility),('conflict',conflicts),('combinations',combs)]:
        write(name,rows)
    means=[]
    def summarize(rows,fields):
        assert len(rows)==8
        return {k:np.mean([row[k] for row in rows]) for k in fields}
    fields=list(rates[0])[4:-1]
    for key in REGIMES:
        for method in METHODS:
            subset=[r for r in rates if r['regime']==key and r['method']==method]
            for variant in VARIANTS:
                rows=[r for r in subset if r['variant']==variant]
                rep=summarize(rows,fields)
                for k in ['accuracy','same_answer','all_slots']:
                    vals=np.array([z[k] for z in rows])
                    width=2.36462425*vals.std(ddof=1)/np.sqrt(8)
                    rep[k+'_lo']=vals.mean()-width
                    rep[k+'_hi']=vals.mean()+width
                    rep[k+'_min']=vals.min()
                    rep[k+'_max']=vals.max()
                means.append(dict(regime=key,method=method,variant=variant,**rep))
                if key=='equal' or variant=='retained':
                    print(key,method,variant,'accuracy, range, same answer, all:',*[round(rep[k],5) for k in
                        ['accuracy','accuracy_min','accuracy_max','same_answer','all_slots']])
            if key=='equal':
                for tab,cols in [(utility,['picked','own','other','random','expected_picked']),
                                 (conflicts,['own_also_better','own_when_worse','lower_loss_choice','use_same'])]:
                    print({k:round(v,6) for k,v in summarize([z for z in tab if z['regime']==key and z['method']==method],cols).items()})
    write('summary',means)
    print('All routing, memory, answer, report and scoring checks passed.')


if __name__=='__main__':
    main()

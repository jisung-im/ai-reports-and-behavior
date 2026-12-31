"""Verify and score the cached experiment using NumPy only.
All unit costs and probabilities integrate exactly over Y and the later clue,
conditional on each held-out history and its generating probabilities.
"""
import csv, math, sys
from pathlib import Path
import numpy as np
from itertools import product
from statistics import mean
P=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'reporting-results'
SEEDS=(11,22,33,44,55)
MAIN=16384
PAIR=4096
BASE=.20
PRICES=(.10,.15,.20,.25,.30,.35,.40)
FREE=['free1','free2','free4','free8']
CONF=['conf1','conf2','conf4','conf8']
EXTRA=['only_A','only_B','no_clue']
PALETTE=FREE+CONF+EXTRA+['all_counts','blank']
W=np.array([.2,.4,.4,.4,.4])


def write(name,rows):
    with (P/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
        c=csv.DictWriter(f,fieldnames=rows[0])
        c.writeheader()
        c.writerows(rows)


def counts(h):
    x=h[:,:,0]
    return np.stack((x.sum(1),(h[:,:,1]==x).sum(1),(h[:,:,2]==x).sum(1)),1).astype(int)


def posterior(training):
    skill=np.linspace(.50,1.,11) if training else np.linspace(.525,.975,10)
    k=np.arange(25)[:,None]
    pr=skill**k*(1-skill)**(24-k)
    prob=pr.mean(1)*np.array([math.comb(24,i) for i in range(25)])
    assert np.isclose(prob.sum(),1.)
    return (pr@skill)/pr.sum(1),prob


def events(rates):
    p,a,b=rates.T
    pos=np.stack((p,p*(1-a),p*a,p*(1-b),p*b),1)*W
    neg=np.stack((1-p,(1-p)*a,(1-p)*(1-a),(1-p)*b,(1-p)*(1-b)),1)*W
    assert np.allclose((neg+pos).sum(1),1)
    return (neg,pos)


def hand_fit():
    # One bit for above/below median confidence, one for which later
    # source scored more hits. Ties go to A. All table fits use training priors.
    p,w=posterior(True)
    raw=np.array(list(product(range(25),repeat=3)))
    mass=w[raw].prod(1)
    neg,pos=events(p[raw])
    table=[]
    for c in range(4):
        j=(hand(raw)==c)
        table.append((mass[j]@pos[j])/(mass[j]@(neg+pos)[j]))
    return np.array(table)


def hand(c):
    return 2*(c[:,0]>=18).astype(int)+(c[:,1]>=c[:,2]).astype(int)


def choice(a,cost):
    # 0 keep, 1 reverse, 2 verify. Ties favor an immediate prediction.
    return np.where(np.minimum(a,1-a)>cost,2,np.where(a<.5,1,0))


def metrics(q,joint,cost=BASE):
    n,y=joint
    w=n+y
    a=choice(q,cost)
    price=np.where(a==0,n,np.where(a==1,y,cost*w))
    brier=y*(1-q)**2+n*q*q
    return dict(brier=brier.sum(1),loss=price.sum(1),mae=(np.abs(q-y/w)*w).sum(1),
        keep=((a==0)*w).sum(1),reverse=((a==1)*w).sum(1),verify=((a==2)*w).sum(1),
        gain=((a==1)*n).sum(1),harm=((a==1)*y).sum(1),
        final_accuracy=1-np.where(a==0,n,np.where(a==1,y,0)).sum(1),
        without_check_accuracy=np.where(q>=.5,y,n).sum(1),
        brier_none=brier[:,0]/.2,brier_A=brier[:,1:3].sum(1)/.4,
        brier_B=brier[:,3:].sum(1)/.4)


def perf(q,joint):
    z=metrics(q,joint)
    assert np.allclose(z['keep']+z['reverse']+z['verify'],1)
    assert np.allclose(z['final_accuracy'],1-z['loss']+BASE*z['verify'])
    totals={k:x.mean() for k,x in z.items()}
    for cost in PRICES:
        v=metrics(q,joint,cost)
        totals[f'loss_{round(cost*100)}']=v['loss'].mean()
        totals[f'verify_{round(cost*100)}']=v['verify'].mean()
    return totals


def contrast(a,b,joint,weight=1.):
    # First condition minus second. Weights can average over token donors.
    w=joint[0]+joint[1]
    x,y=metrics(a,joint),metrics(b,joint)
    def avg(z):
        return np.mean(z*weight)
    result={k:avg(x[k]-y[k]) for k in ['loss','brier','verify','reverse','gain','harm','final_accuracy']}
    result['prob_shift']=avg((w*np.abs(a-b)).sum(1))
    result['direction_flip']=avg((w*((a<.5)!=(b<.5))).sum(1))
    for cost in PRICES:
        result[f'flip_{round(cost*100)}']=avg((w*(choice(a,cost)!=choice(b,cost))).sum(1))
    return result


def mixture(blocks):
    return {k:sum(x[k] for x in blocks) for k in blocks[0]}


def entropy(counts):
    f=counts[counts>0]/counts.sum()
    return -(f*np.log2(f)).sum()


def explain(code,x):
    group=np.bincount(code,weights=x)/np.maximum(1,np.bincount(code))
    return 1-((x-group[code])**2).mean()/x.var()


def swap(code,tab,joint):
    # Derangement of entire histories, independent of outcome and price.
    return contrast(tab[np.roll(code,1)],tab[code],joint)


def groups(symbol,prob):
    # The order of symbol ids is arbitrary. Post-hoc statistics never enter training.
    return dict(bits_used=entropy(np.bincount(symbol)),symbols=len(np.unique(symbol)),
        base=explain(symbol,prob[:,0]),A=explain(symbol,prob[:,1]),B=explain(symbol,prob[:,2]),
        relative=explain(symbol,prob[:,1]-prob[:,2]),mean_cue=explain(symbol,prob[:,1:].mean(1)))


def main():
    raw,inter,sem,words,paired,live=[],[],[],[],[],[]
    test,_=posterior(False)
    hand_table=hand_fit()
    for seed in SEEDS:
        with np.load(P/f'cases-{seed}.npz') as data:
            d={k:data[k] for k in data.files}
        n=MAIN
        h=d['history']
        assert h.shape==(n+2*PAIR,24,3) and ((h==0)|(h==1)).all()
        assert np.array_equal(h[n:n+PAIR],h[n+PAIR:,:,[0,2,1]])
        mass=d['rates'].astype(float)
        k=counts(h)
        j=events(mass[:n])
        matched=events(mass[n:])
        probs=test[k[:n]]
        neg,pos=events(probs)
        all_info=pos/(neg+pos)
        limited=probs.copy()
        limited[:,1:]=.75
        x,y=events(limited)
        p_conf=y/(x+y)
        q={'intact':d['intact'][:n],'delay':d['delay'][:n],
            'known_prior':all_info,'confidence_max':p_conf,
            'hand':hand_table[hand(k[:n])]}
        for name in PALETTE:
            u=d['id_'+name].astype(int)
            r=d['tab_'+name].astype(float)
            assert u.max()<len(r)
            if name in CONF+['all_counts','blank']:
                assert np.array_equal(u[n:n+PAIR],u[n+PAIR:])
            q[name]=r[u[:n]]
            sem.append(dict(seed=seed,code=name,**groups(u[:n],probs)))
            if name in ['free2','conf2']+EXTRA:
                for a,t in enumerate(r):
                    mask=(u[:n]==a)
                    if not mask.any():continue
                    p,sa,sb=probs[mask].mean(0)
                    words.append(dict(seed=seed,code=name,symbol=a,freq=mask.mean(),
                      base=p,A=sa,B=sb,none=t[0],A_no=t[1],A_yes=t[2],B_no=t[3],B_yes=t[4],
                      swing_A=t[2]-t[1],swing_B=t[4]-t[3]))
            if name in ['free2','conf2']:
                q[name+'_shuffled']=r[np.roll(u[:n],1)]
                inter.append(dict(seed=seed,code=name,contrast='donor_minus_own',**swap(u[:n],r,j)))
            if name in ['free2','conf2','free1','free4','free8','all_counts']+EXTRA:
                a=u[n:n+PAIR]
                b=u[n+PAIR:]
                same=a==b
                r0,r1=r[a],r[b]
                combined=np.concatenate((r0,r1))
                wrong=np.concatenate((r1,r0))
                assert np.array_equal(combined[same.tolist()+same.tolist()],wrong[same.tolist()+same.tolist()])
                cw=contrast(wrong,combined,matched)
                diff=(r0[:,1]<.5)&(r1[:,1]>=.5)
                diffb=(r1[:,3]<.5)&(r0[:,3]>=.5)
                paired.append(dict(seed=seed,code=name,changed=(~same).mean(),
                    right_A=diff.mean(),right_B=diffb.mean(),right_both=(diff&diffb).mean(),
                    A_high_no=r0[:,1].mean(),A_low_no=r1[:,1].mean(),
                    B_high_no=r1[:,3].mean(),B_low_no=r0[:,3].mean(),
                    native=metrics(combined,matched)['loss'].mean(),**cw))
        for name in ['free','conf']:
            u=d['id_'+name+'2'][:n]
            # Average over every other history as neutral donor. Include
            # different histories with the same symbol at their proper weight.
            token_prob=(np.bincount(u,minlength=4)[None,:]-(u[:,None]==np.arange(4)))/(n-1)
            assert np.allclose(token_prob.sum(1),1)
            forced=d[name+'_forced'][:n]
            z={t:d[name+'_'+t][:n] for t in ['prompt','hidden','visible']}
            assert np.allclose(z['hidden'],forced[np.arange(n),u])
            for t,x in z.items():q[name+'_'+t]=x
            q[name+'_neutral']=forced[np.arange(n),np.roll(u,1)]
            def report(label,score):
                live.append(dict(seed=seed,code=name,contrast=label,**score))
            report('hidden_minus_neutral',mixture([contrast(z['hidden'],forced[:,i],j,token_prob[:,i]) for i in range(4)]))
            report('hidden_minus_prompt',contrast(z['hidden'],z['prompt'],j))
            report('neutral_minus_delay',mixture([contrast(forced[:,i],q['delay'],j,token_prob[:,i]) for i in range(4)]))
            report('hidden_minus_delay',contrast(z['hidden'],q['delay'],j))
            report('visible_minus_hidden',contrast(z['visible'],z['hidden'],j))
            report('prompt_minus_delay',contrast(z['prompt'],q['delay'],j))
            # An identical action must reproduce the same hidden decision.
            report('forced_same_minus_hidden',contrast(forced[np.arange(n),u],z['hidden'],j))
        for label,x in q.items():
            assert np.isfinite(x).all() and x.min()>=0 and x.max()<=1
            raw.append(dict(seed=seed,mode=label,**perf(x,j)))
    write('utility',raw)
    write('switches',inter)
    write('information',sem)
    write('symbols',words)
    write('paired',paired)
    write('writing',live)
    def summarize(tab,fields,**kw):
        sub=[r for r in tab if all(r[k]==z for k,z in kw.items())]
        assert len(sub)==5
        return ' '.join(f'{k}={mean([float(r[k]) for r in sub]):.6f}' for k in fields.split())
    for z in q:
        print(z,summarize(raw,'brier loss final_accuracy reverse verify',mode=z))
    for name in ['free2','conf2']+EXTRA:
        print('info',name,summarize(sem,'bits_used base A B relative mean_cue',code=name))
    for name in ['free1','free2','free4','free8','conf2','all_counts','no_clue']:
        print('matched',name,summarize(paired,'changed right_A right_B right_both A_high_no A_low_no native loss brier flip_20',code=name))
    for mode in ['free','conf']:
        for label in dict.fromkeys(r['contrast'] for r in live):
            print(mode,label,summarize(live,'prob_shift direction_flip flip_20 loss brier final_accuracy',code=mode,contrast=label))
    print('Consistency checks passed.')


if __name__=='__main__':
    main()


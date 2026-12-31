"""Supplementary diagnostics. Read only simulation caches. Requires NumPy."""
import numpy as np
import score_private as s


def matched_donors(x,level):
    # Rotate donors within *exact* public sequence and private severity.
    # Every donor comes from another trial. Preserve the joint histogram.
    idx=np.lexsort((level,x))
    label=2*x[idx]+level[idx]
    starts=np.flatnonzero(np.r_[True,np.diff(label)!=0])
    ends=np.r_[starts[1:],len(idx)]
    assert ((ends-starts)>1).all()
    donors=np.roll(idx,1)
    donors[starts]=idx[ends-1]
    pos=np.empty(len(idx),dtype=int)
    pos[idx]=donors
    assert (level[pos]==level).all() and (x[pos]==x).all()
    assert (pos!=np.arange(len(pos))).all()
    return pos


def main():
    diag,sw,cue,noise=[],[],[],[]
    for seed in s.SEEDS:
        with np.load(s.P/f'trials-{seed}.npz') as z:
            d={k:z[k] for k in z.files}
        pub,base,own,peer,known=s.readers(d)
        for name in ['primary','equal','novel']:
            a=d[name]
            x=a[:,0]
            e=a[:,4:6]!=a[:,1:2]
            level=a[:,2:4]
            code=a[:,6:8]
            xx=np.broadcast_to(x[:,None],e.shape)
            mm=own[xx,code]
            alt=known[level,xx,code]
            correct=pub[level,xx]
            shuffle=np.stack([matched_donors(x,level[:,j]) for j in range(2)],1)
            moved=np.take_along_axis(mm,shuffle,axis=0)
            assert np.array_equal(np.sort(mm,axis=0),np.sort(moved,axis=0))
            info=s.rank(mm,e)
            eq=s.rank(alt,e)
            diag.append(dict(seed=seed,condition=name,n=len(x),
                 permuted=s.brier(moved,e),actual=s.brier(mm,e),
                 paired_gain=s.brier(moved,e)-s.brier(mm,e),
                 known_level_gap=s.brier(correct,e)-s.brier(alt,e),
                 recalibrated_ranking=eq['ranking'],**info))
            if name!='primary':continue
            for change in [0,1]:
                take=a[:,8]==change
                given=own[x[take,None],a[take,9:11]]
                auth=e[take,::-1] if change else e[take]
                direct=s.brier(given,auth)
                across=s.brier(given,auth[:,::-1])
                reference=s.brier(base[x[take,None]],auth)
                r=s.rank(given,auth)
                sw.append(dict(seed=seed,route='exchange' if change else 'keep',pairs=take.sum(),
                         author=direct,non_author=across,public=reference,
                         gap=across-direct,advantage=reference-direct,**r))
            # Verify that a signed answer is not simply broadcast.
            # The table below describes unconditional balance. The program
            # separately checks global sign symmetry for each sample.
            for j in range(4):
                mask=code==j
                cue.append(dict(seed=seed,symbol=j,answer1=a[:,4:6][mask].mean(),
                            magnitude=abs(d['codebook'][j].mean()),
                            spread=d['codebook'][j].std(),error=e[mask].mean(),
                            share=mask.mean(),extra_noise=level[mask].mean()))
            # Analytic stress test: the eventual target can reverse with
            # independent probability u. All policies know this rate.
            for u in [0,.10,.25,.5]:
                truth=u+(1-2*u)*s.risk(s.POST[x,None],a[:,4:6])
                for label,prob in [('author',mm),('other',mm[:,::-1]),('public',base[x,None]),
                                   ('peer_aware',peer[xx,code[:,::-1]])]:
                    pred=u+(1-2*u)*prob
                    loss=np.mean((pred-truth)**2+truth*(1-truth))
                    noise.append(dict(seed=seed,reversal=u,method=label,
                               expected_brier=loss,expected_cost_20=np.where(pred>.20,.20,truth).mean()))
    s.write('matched',diag)
    s.write('routing',sw)
    s.write('polarity',cue)
    s.write('extra_noise',noise)
    for name in ['primary','equal','novel']:
        group=[r for r in diag if r['condition']==name]
        print(name,{k:round(np.mean([r[k] for r in group]),7) for k in group[0] if k not in ('seed','condition')})
    for name in ['keep','exchange']:
        group=[r for r in sw if r['route']==name]
        print(name,'discordant',sum(r['discordant'] for r in group))
        for key in ('author','non_author','public','gap','advantage','ranking'):
            print(key,{k:round(float(v),7) for k,v in s.summary([r[key] for r in group]).items()})
    print('Fraction positive for individual symbols, range',min(r['answer1'] for r in cue),max(r['answer1'] for r in cue))


if __name__=='__main__':
    main()

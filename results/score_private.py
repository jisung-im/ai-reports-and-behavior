"""Score caches only. No trained weights or GPU required. Usage: python score_private.py [dir]"""
import csv, math, sys
from pathlib import Path
import numpy as np

SEEDS=(11,22,33,44,55,66,77,88)
P=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'private-results'
POST=np.array([1/(1+3.**(5-2*x.bit_count())) for x in range(32)])


def write(name,rows):
    with (P/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def risk(p,q):
    # Lamp probability p and probability q of decision 1.
    return p*(1-q)+(1-p)*q


def brier(f,y):
    return float(np.mean((f-y)**2))


def summary(x):
    return dict(mean=np.mean(x),minimum=np.min(x),maximum=np.max(x),
                low95=np.mean(x)-2.36462425*np.std(x,ddof=1)/np.sqrt(len(x)),
                high95=np.mean(x)+2.36462425*np.std(x,ddof=1)/np.sqrt(len(x)),
                positive=sum(u>0 for u in x))


def readers(d):
    # A public observer knows each model, so can integrate all private
    # noise exactly. The learned note decoder is calibrated on disjoint
    # traces from all 32 possible public strings. Inputs are just string
    # and symbol. The decision frequency is measured without error labels.
    z=d['trace'].astype(float)
    sd=d['sigmas'][:,None]/np.sqrt(z.shape[1])
    q=np.vectorize(lambda t: .5*math.erfc(-t/math.sqrt(2)))(z.mean(1)[None]/sd)
    pub=risk(POST,q)
    c=d['calibration'].astype(float)
    assert c.shape==(3,32,4,2) and (c.sum((2,3))==16384).all()
    freq=c.sum(3)
    overall=pub[:2].mean(0)
    # One pseudo-count at the public prior for low-frequency cells.
    own=(risk(POST[:,None],(c[:2,:,:,1].sum(0)+q[:2].mean(0)[:,None])/
                        (freq[:2].sum(0)+1)))
    # A peer-aware reader can exploit the fact that exactly one copy
    # received more noise. Integrate over the inferred donor condition.
    peer=(freq[0]*pub[1,:,None]+freq[1]*pub[0,:,None]+overall[:,None])/(freq[:2].sum(0)+1)
    known=risk(POST[None,:,None],(c[:,:,:,1]+q[:,:,None])/(freq+1))
    return pub,overall,own,peer,known


def audit(d):
    a=d['primary']
    assert len(a)==131072 and a.shape[1]==11
    assert (a[:,2]+a[:,3]==1).all() and a[:,2].sum()==len(a)//2
    assert a[:,8].sum()==len(a)//2
    for name in ('primary','equal','novel','shared','unreadable'):
        r=d[name]
        assert np.array_equal(a[:,:2],r[:,:2]) and np.array_equal(a[:,8],r[:,8])
        assert np.array_equal(np.where(r[:,8:9]>0,r[:,[7,6]],r[:,6:8]),r[:,9:11])
        assert (r[:,6:8]<4).all()
    assert (d['shared'][:,4]==d['shared'][:,5]).all()
    assert (d['shared'][:,6]==d['shared'][:,7]).all()
    assert (d['unreadable'][:,6]==d['unreadable'][:,7]).all()
    assert np.array_equal(a[:,4:6],d['unreadable'][:,4:6])
    # Independently recover both answers and symbols from cached samples.
    sample=d['sample'].astype(float)
    assert np.array_equal(sample.sum(-1)>0,a[:len(sample),4:6])
    book=d['codebook'].astype(float)
    for view in (sample,-sample):
        pos=np.sort(view,axis=-1)
        neg=-pos[:,:,::-1]
        distances=[((o[:,:,None]-book)**2).sum(-1) for o in (pos,neg)]
        assert np.array_equal(np.minimum(*distances).argmin(-1),a[:len(sample),6:8])


def rank(pred,wrong):
    # Balanced ties. Restrict to exactly one wrong answer in a pair.
    disc=wrong[:,0]!=wrong[:,1]
    x=pred[disc]
    diff=np.where(wrong[disc,0],x[:,0]-x[:,1],x[:,1]-x[:,0])
    return dict(discordant=int(disc.sum()),ranking=np.mean(diff>0)+.5*np.mean(diff==0),
              tied=np.mean(diff==0),decisive=np.mean(diff[diff!=0]>0) if (diff!=0).any() else '')


def score(seed,d,main,swap,controls,usage,costs,cal_rows):
    audit(d)
    pub,public,own,peer,known=readers(d)
    a=d['primary']
    x=a[:,0]
    y=a[:,1]
    answer=a[:,4:6]
    level=a[:,2:4]
    wrong=answer!=y[:,None]
    after=risk(POST[x,None],answer)
    ids=a[:,6:8]
    u=own[x[:,None],ids]
    v=peer[x[:,None],ids[:,::-1]]
    o=public[x,None]
    informed=pub[level,x[:,None]]
    z=known[level,x[:,None],ids]
    # Integrate over the unknown lamp conditional on the observed responses.
    # With a response visible, conditional variance is the attainable bound.
    def exp_score(q):
        return ((q-after)**2+after*(1-after)).mean()
    m=dict(seed=seed,n=len(a),error=wrong.mean(),baseline_error=wrong[level==0].mean(),
           impaired_error=wrong[level==1].mean(),own=brier(u,wrong),public=brier(o,wrong),
           opposite=brier(u[:,::-1],wrong),peer_aware=brier(v,wrong),
           disclosed=brier(after,wrong),level_public=brier(informed,wrong),level_own=brier(z,wrong),
           gain_public=brier(o,wrong)-brier(u,wrong),
           gain_other=brier(u[:,::-1],wrong)-brier(u,wrong),
           gain_peer_aware=brier(v,wrong)-brier(u,wrong),
           gain_given_level=brier(informed,wrong)-brier(z,wrong),
           expected_public=exp_score(o),expected_own=exp_score(u),
           expected_gain=exp_score(o)-exp_score(u),
           expected_gap=exp_score(u[:,::-1])-exp_score(u),**rank(u,wrong))
    main.append(m)
    # Score one common, blinded decoder on actually delivered symbols.
    incoming=own[x[:,None],a[:,9:11]]
    assert np.array_equal(incoming,np.where(a[:,8:9],u[:,::-1],u))
    for change in (0,1):
        take=a[:,8]==change
        holder_pred=incoming[take]
        for j in range(2):
            author=j^change
            f=holder_pred[:,j]
            original=wrong[take,author]
            other=wrong[take,1-author]
            b=public[x[take]]
            swap.append(dict(seed=seed,route=('keep','exchange')[change],n=int(take.sum()),
                      holder='AB'[j],author='AB'[author],
                      predict_A=brier(f,wrong[take,0]),predict_B=brier(f,wrong[take,1]),
                      author_loss=brier(f,original),non_author_loss=brier(f,other),
                      public_loss=brier(b,original),author_gain=brier(b,original)-brier(f,original),
                      author_gap=brier(f,other)-brier(f,original),
                      holder_gain=brier(b,wrong[take,j])-brier(f,wrong[take,j]),
                      held_ranking=rank(holder_pred,wrong[take])['ranking']))
    for name in ('equal','novel','shared','unreadable'):
        t=d[name]
        q=t[:,6:8]
        e=t[:,4:6]!=y[:,None]
        base=o if name in ('shared','unreadable') else pub[t[:,2:4],x[:,None]]
        # For tests at a single noise level, also use the reader calibrated
        # on disjoint data at that level. Keep the primary decoder unchanged
        # as a separate diagnostic, especially at the unseen noise level.
        frozen=own[x[:,None],q]
        fitted=known[t[:,2:4],x[:,None],q] if name in ('equal','novel') else (
                frozen if name=='shared' else np.broadcast_to(base,e.shape))
        controls.append(dict(seed=seed,condition=name,error=e.mean(),public=brier(base,e),
                   self=brier(fitted,e),other=brier(fitted[:,::-1],e),
                   self_gain=brier(base,e)-brier(fitted,e),
                   gap=brier(fitted[:,::-1],e)-brier(fitted,e),
                   frozen_gain=brier(base,e)-brier(frozen,e),
                   frozen_gap=brier(frozen[:,::-1],e)-brier(frozen,e),
                   same_code=np.mean(q[:,0]==q[:,1])))
    for j in range(4):
        where=ids==j
        usage.append(dict(seed=seed,code=j,frequency=where.mean(),error=wrong[where].mean(),
                    forecast=u[where].mean(),impaired=level[where].mean(),
                    center_mean=abs(d['codebook'][j].mean()),center_sd=d['codebook'][j].std()))
    for k in range(32):
        for j in range(4):
            cal_rows.append(dict(seed=seed,sequence=format(k,'05b'),code=j,lamp1=POST[k],
                       public=public[k],self=own[k,j],peer=peer[k,j],
                       normal_public=pub[0,k],noisy_public=pub[1,k]))
    for label,f in [('author',u),('other',u[:,::-1]),('public',o),
                  ('peer_aware',v),('revealed_answer',after)]:
        for price in (.05,.10,.15,.20,.25,.30):
            pay=f>price
            costs.append(dict(seed=seed,method=label,price=price,verify=pay.mean(),
                        loss=np.where(pay,price,wrong).mean(),
                        expected_loss=np.where(pay,price,after).mean()))


def main():
    rows,swap,controls,usage,costs,cal=[],[],[],[],[],[]
    for seed in SEEDS:
        with np.load(P/f'trials-{seed}.npz') as z:
            d={k:z[k] for k in z.files}
        score(seed,d,rows,swap,controls,usage,costs,cal)
    summary_rows=[]
    for label,data,fields in [('primary',rows,list(rows[0])[2:])]+[
          (route+'_'+holder,[r for r in swap if r['route']==route and r['holder']==holder],
                       list(swap[0])[5:]) for route in ('keep','exchange') for holder in ('A','B')]+[
          (name,[r for r in controls if r['condition']==name],list(controls[0])[2:])
          for name in ('equal','novel','shared','unreadable')]:
        print(label)
        assert len(data)==8
        for k in fields:
            stat=summary([r[k] for r in data])
            summary_rows.append(dict(condition=label,field=k,**stat))
            if k in ('error','baseline_error','impaired_error','own','public','opposite','peer_aware',
                     'disclosed','gain_public','gain_other','gain_peer_aware','gain_given_level',
                     'expected_gain','ranking','tied','decisive','predict_A','predict_B','author_gain',
                     'author_gap','held_ranking','self_gain','gap','frozen_gain','frozen_gap','same_code'):
                print(k,round(stat['mean'],7),[round(stat[z],7) for z in ('minimum','maximum')],stat['positive'])
    for name,arr in [('main',rows),('exchange',swap),('controls',controls),('symbols',usage),
                     ('prices',costs),('reader',cal),('summary',summary_rows)]:
        write(name,arr)
    print('All pair, route, replay, sign and identity checks passed.')


if __name__=='__main__':
    main()


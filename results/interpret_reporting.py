"""Post-fit interpretation, matched counterfactuals and optional no-feedback study."""
import csv
import numpy as np
import score_reporting as g


def read(name):
    with (g.P/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def roles(table):
    # Align ids retrospectively. Use learned response profiles, not frequencies.
    high=int(table[:,0].argmax())
    a=int(table[:,1].argmin())
    b=int(table[:,3].argmin())
    assert len({high,a,b})==3
    rest=next(k for k in range(4) if k not in (high,a,b))
    return dict(strong=high,cautious=rest,trust_A=a,trust_B=b)


def fit_table():
    syms=read('symbols')
    aligned,matched,forms,formscore=[],[],[],[]
    for seed in g.SEEDS:
        with np.load(g.P/f'cases-{seed}.npz') as z:
            table=z['tab_free2']
            for role,u in roles(table).items():
                row,=[r for r in syms if int(r['seed'])==seed and r['code']=='free2' and int(r['symbol'])==u]
                aligned.append(dict(role=role,**row))
            main,pair=g.MAIN,g.PAIR
            rates=z['rates'].astype(float)
            for name in ['free2','free4','free8','conf2','all_counts','no_clue']:
                u=z['id_'+name][main:]
                tab=z['tab_'+name]
                x,y=tab[u[:pair]],tab[u[pair:]]
                a,b=g.choice(x,.20),g.choice(y,.20)
                rightA=(a[:,1]==1)&(b[:,1]==2)
                rightB=(b[:,3]==1)&(a[:,3]==2)
                correct_keep=(a[:,2]==0)&(b[:,4]==0)
                matched.append(dict(seed=seed,mode=name,reverse_high_A=(a[:,1]==1).mean(),
                     check_low_A=(b[:,1]==2).mean(),reverse_high_B=(b[:,3]==1).mean(),
                     check_low_B=(a[:,3]==2).mean(),good_A=rightA.mean(),good_B=rightB.mean(),
                     good_both=(rightA&rightB).mean(),affirm_strong=correct_keep.mean()))
            targets=[z['id_free2'][:main],z['id_conf2'][:main]]
        if not (g.P/f'formation-{seed}.npz').exists():continue
        j=g.events(rates[:main])
        with np.load(g.P/f'formation-{seed}.npz') as z:
            targets.append(z['tag'])
            for width in (32,4):
                for kind in ('required','control'):
                    key=kind+str(width)
                    pred=z[key].astype(float)
                    emitted=z[key+'_emit']
                    for idx,label in enumerate(('delay','free','confidence','copy','sham')):
                        xx=pred[idx]
                        assert (xx>=0).all() and (xx<=1).all()
                        costs=g.metrics(xx,j)
                        formscore.append(dict(seed=seed,width=width,kind=kind,prompt=label,
                             accuracy=(emitted[idx]==targets[idx-1]).mean() if idx in (1,2,3) else '',
                             brier=costs['brier'].mean(),loss=costs['loss'].mean(),
                             gain=costs['gain'].mean(),harm=costs['harm'].mean()))
                        if idx==0:continue
                        for other in ([0,3,4] if idx in (1,2) else [0]):
                            forms.append(dict(seed=seed,width=width,kind=kind,prompt=label,
                                 reference={0:'delay',3:'copy',4:'sham'}[other],
                                 **g.contrast(xx,pred[other],j)))
    g.write('meanings',aligned)
    g.write('matched_actions',matched)
    if forms:
        assert len(forms)==160
        g.write('formation',forms)
        g.write('emission',formscore)
    def show(rows,fields,**filters):
        sel=[r for r in rows if all(r[k]==v for k,v in filters.items())]
        assert len(sel)==5
        print(*filters.values(),*(f'{k}={np.mean([float(r[k]) for r in sel]):.6f}' for k in fields.split()))
    for key in ['strong','cautious','trust_A','trust_B']:
        show(aligned,'freq base A B none A_no B_no A_yes B_yes',role=key)
    for key in ['free2','conf2','free4','free8']:
        show(matched,'reverse_high_A check_low_A good_A good_B good_both',mode=key)
    if forms:
        for width in (32,4):
            for label in ('free','confidence','copy','sham'):
                if label not in ('sham',):
                    show(formscore,'accuracy loss brier',width=width,kind='required',prompt=label)
                for ref in (['delay','copy'] if label in ('free','confidence') else ['delay']):
                    for kind in (['required','control'] if ref=='delay' else ['required']):
                        show(forms,'flip_20 prob_shift loss brier',width=width,kind=kind,prompt=label,reference=ref)


if __name__=='__main__':
    fit_table()

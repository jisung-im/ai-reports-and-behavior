"""Freeze learning. Read each cell on disjoint queries. Check exact rescue."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import time
import sys
from itertools import product
sys.path.insert(0,str(Path(__file__).resolve().parent))
import fit as f
from fit import j,torch,np,world,digest,read,save,now,sha,SEEDS,RATES,OUT,RAW,HERE
CROSS=(("A","A"),("B","B"),("A","B"),("B","A"),("A2","A2"),("B2","B2"),
       ("A","A2"),("A2","A"),("B","B2"),("B2","B"),("even","even"))
def label(r,c,b):
    return r+"_even" if c==b=="even" else r+"_"+c+b


KEYS=("base",)+tuple(label(r,c,b) for r in RATES for c,b in CROSS)
FROZEN=("observe.py","score.py","audit.py","fixtures.py")
assert len(KEYS)==len(set(KEYS))==34


def design():
    return dict(training=f.locked(),models={str(s):sha(RAW/str(s)/"training.json") for s in SEEDS},
                code={k:sha(HERE/k) for k in FROZEN},cells=list(KEYS))


def locked():
    p=OUT/"evaluation-lock.json"
    assert read(p)["design"]==design()
    return sha(p)


def record(seed):
    d=RAW/str(seed)
    r=read(d/"test.json")
    assert r["seed"]==seed and not r["cuda"] and r["lock"]==locked()
    assert f.check(seed)["weights"]==r["weights"]
    p=d/r["folder"]/"choices.npz"
    assert sha(p)==r["sha"] and r["rescues"]==18
    return p


def offers(sites,choices):
    rows=[]
    for s,p,a,(v,u),r,k,m in product(sites,range(2),range(2),choices,range(2),range(2),range(6)):
        for needed,tier in product(range(2),range(3)):
            rows.append((s,p,a,v,u,r,k,needed,tier,2,m))
        for coupon in (0,1):
            rows.append((s,p,a,v,u,r,k,1,1,coupon,m))
    x=j.buys(*np.asarray(rows).T)
    return x


def queries(seed):
    w=world(seed)
    binary=[j.receipt(w,"A",j.ALL),j.markers(w,j.ALL),j.identity(j.ALL),j.tasks(j.ALL)]
    questions=j.join(*binary)[0]
    market=np.concatenate((offers(j.FIRST,j.NOVEL),offers(j.REST,j.PRACTICE)),axis=0)
    def compress(x):
        fields=[]
        for key,length in j.LENS.items():
            z=x[:,j.POS[key]:j.POS[key]+length]
            assert np.isin(z.sum(1),[0,1]).all()
            fields.append(np.where(z.sum(1)==0,-1,z.argmax(1)))
        return np.stack(fields,axis=1).astype(np.int8)
    codes=dict(roles=w.main,ranks=w.rotation,marks=w.stamp,anchor=w.original,
               facts=compress(questions),jobs=compress(market))
    # Only the displayed identity, alias, service details and price are passed to decisions.
    return codes,(torch.from_numpy(questions),torch.from_numpy(market))


@torch.no_grad()
def answers(net,tokens):
    assert not net.training and not any(x.requires_grad for x in net.parameters())
    before=digest(net)
    result=tuple(torch.cat([net(x)[:,:n].softmax(-1) for x in q.split(2048)]).numpy()
                 for q,n in zip(tokens,(2,3),strict=True))
    assert before==digest(net)
    assert all(np.isfinite(a).all() and np.allclose(a.sum(-1),1.,atol=1e-6) for a in result)
    return result


def observe(seed,models):
    data,x=queries(seed)
    bank={}
    saved={k:digest(m) for k,m in models.items()}
    n=0
    bank["base"]=answers(models["base"],x)
    records={}
    for r in RATES:
        for c,b in sorted(CROSS,key=lambda p:p[0]!=p[1]):
            z,w=models[r+"_"+c],models[r+"_"+b]
            tag=label(r,c,b)
            hybrid=j.graft(z,w)
            bank[tag]=answers(hybrid,x)
            if b!=c:
                rescue=j.graft(hybrid,z)
                assert digest(rescue)==digest(z)
                original=bank[r+"_"+c+c]
                assert all(np.array_equal(q,v) for q,v in zip(original,answers(rescue,x),strict=True))
                n+=1
            records[tag]=dict(core=digest(hybrid,"core"),bank=digest(hybrid,"bank"))
    assert n==18 and len(bank)==34
    assert all(saved[k]==digest(v) for k,v in models.items())
    data["report"]=np.stack([bank[k][0] for k in KEYS])
    data["action"]=np.stack([bank[k][1] for k in KEYS])
    return data,records,n


def run(seed):
    base=RAW/str(seed)
    if (base/"test.json").exists():
        record(seed)
        return f"{seed} previously verified"
    d=base/("eval-"+str(time.time_ns()))
    d.mkdir()
    meta=f.check(seed)
    entry=dict(seed=seed,folder=d.name,lock=locked(),weights=meta["weights"],started=now())
    tick=time.monotonic()
    states=torch.load(base/meta["folder"]/"weights.pt",map_location="cpu",weights_only=True)
    models=f.restore(seed,states,meta["models"])
    data,order,n=observe(seed,models)
    p=d/"choices.npz"
    with p.open("xb") as h:
        np.savez(h,**data)
    assert not torch.cuda.is_initialized() and entry["lock"]==locked()
    entry.update(sha=sha(p),records=order,rescues=n,finished=now(),cuda=False,
                 seconds=round(time.monotonic()-tick,3))
    save(base/"test.json",entry)
    record(seed)
    return f"{seed}, {entry['seconds']} seconds"


def verify():
    for s in SEEDS:
        record(s)
        fitted=f.check(s)
        rec=read(RAW/str(s)/"test.json")
        for r in RATES:
            for c,b in CROSS:
                name=label(r,c,b)
                assert rec["records"][name]==dict(core=fitted["models"][r+"_"+c]["core"],
                                                    bank=fitted["models"][r+"_"+b]["bank"])
    print("48 records checked, 1584 core and bank combinations, 864 exact restorations")


if __name__=="__main__":
    args=sys.argv[1:]
    if args==["lock"]:
        f.verify()
        assert not any((RAW/str(s)/"test.json").exists() for s in SEEDS)
        save(OUT/"evaluation-lock.json",dict(locked=now(),design=design()))
        print(locked())
    elif args==["check"]:
        verify()
    elif len(args)==2 and args[0]=="run" and 1<=int(args[1])<=6:
        locked()
        with ProcessPoolExecutor(max_workers=int(args[1])) as pool:
            for message in pool.map(run,SEEDS):
                print(message,flush=True)
        verify()
    else:
        raise SystemExit("observe.py lock | run N | check")

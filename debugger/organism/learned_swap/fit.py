"""Paired learner checkpointing, schedules and integrity records."""
from pathlib import Path
from datetime import datetime,timezone
from concurrent.futures import ProcessPoolExecutor
import sys
import time
import hashlib
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import practice as train
from practice import j,torch,np,digest,world
from joint import HERE,OUT,RAW

SEEDS=tuple(range(979301,979349))
RATES={"equal":1.,"slow":.25,"fast":4.}
PLAN={"width":160,"common":1536,"experience":640,"lr":.003,"later":.0015}
BRANCHES=("A","B","A2","B2","even")
STATES=("base",)+tuple(p+"_"+b for p in RATES for b in BRANCHES)


def now():
    return datetime.now(timezone.utc).isoformat()


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def save(path,data):
    with path.open("x",encoding="utf8",newline="") as f:
        print(json.dumps(data,allow_nan=False,sort_keys=True,indent=2),file=f)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plan():
    files=("protocol.md","joint.py","practice.py","fit.py","controls.py","pilot.py")
    return dict(settings=PLAN,rates=RATES,members=list(SEEDS),keys=list(STATES),
                files={k:sha(HERE/k) for k in files},development=sha(OUT/"development.md"))


def locked():
    f=OUT/"training-lock.json"
    assert __debug__ and read(f)["plan"]==plan()
    return sha(f)


def check(seed):
    folder=RAW/str(seed)
    z=read(folder/"training.json")
    assert z["seed"]==seed and not z["cuda"] and z["lock"]==locked()
    assert sorted(z["models"])==sorted(STATES)
    assert len({row["core"] for row in z["models"].values()})==len(STATES)
    assert len({row["bank"] for row in z["models"].values()})==len(STATES)
    f=folder/z["folder"]/"weights.pt"
    assert sha(f)==z["weights"]
    return z


def distance(pre,post):
    out={}
    u=dict(pre.named_parameters())
    v=dict(post.named_parameters())
    for group in ("bank","core"):
        sel=[k for k in u if (k=="bank")==(group=="bank")]
        sq=lambda x:sum(float(t.double().square().sum()) for t in x)
        out[group+"_change"]=(sq([u[k]-v[k] for k in sel])/sq([u[k] for k in sel]))**.5
        assert out[group+"_change"]>0
    return out


def acquire(seed,settings=PLAN,scales=RATES,names=BRANCHES):
    start=time.monotonic()
    weights={}
    metadata={}
    original,stats=train.start(seed,settings["width"],settings["common"],settings["lr"])
    def keep(key,model,learning):
        assert all(torch.isfinite(v).all() for v in model.parameters())
        record=dict(network=digest(model),core=digest(model,"core"),bank=digest(model,"bank"),**learning)
        if model is not original:
            record.update(distance(original,model))
        metadata[key]=record
        weights[key]=model.state_dict()
    keep("base",original,stats)
    for price,scale in scales.items():
        for name in names:
            story=name.replace("2","")
            r=int(name.endswith("2"))
            model,results=train.branch(original,seed,story,settings["experience"],settings["later"],r,scale)
            assert digest(original)==metadata["base"]["network"]
            keep(price+"_"+name,model,results)
    assert not torch.cuda.is_initialized()
    return weights,metadata,round(time.monotonic()-start,3)


def restore(seed,weights,metadata):
    models={}
    for name,sd in weights.items():
        net=j.Agent(seed,sd["bank"].shape[1]).eval().requires_grad_(False)
        net.load_state_dict(sd,strict=True)
        assert metadata[name]["bank"]==digest(net,"bank")
        assert metadata[name]["core"]==digest(net,"core")
        assert metadata[name]["network"]==digest(net)
        models[name]=net
    return models


def run(seed):
    assert seed in SEEDS
    folder=RAW/str(seed)
    if (folder/"training.json").exists():
        check(seed)
        return f"{seed} checked"
    out=folder/("learn-"+str(time.time_ns()))
    out.mkdir(parents=True)
    row=dict(lock=locked(),seed=seed,started=now(),folder=out.name,torch=str(torch.__version__),
             numpy=np.__version__,python=sys.version,parameters=sum(x.numel() for x in j.Agent(seed,160).parameters()))
    weights,metadata,seconds=acquire(seed)
    p=out/"weights.pt"
    torch.save(weights,p)
    restored=torch.load(p,weights_only=True,map_location="cpu")
    assert list(restore(seed,restored,metadata))==list(STATES)
    assert not torch.cuda.is_initialized() and row["lock"]==locked()
    row.update(models=metadata,seconds=seconds,finished=now(),cuda=False,weights=sha(p))
    save(folder/"training.json",row)
    check(seed)
    return f"{seed} 16 checkpoints verified, {seconds} s"


def verify():
    rows=[check(s) for s in SEEDS]
    for kind in ("bank","network","core"):
        assert len({z[kind] for r in rows for z in r["models"].values()})==len(STATES)*len(SEEDS)
    print("48 paired starts, 768 distinct cores and banks, CPU and locks verified")


if __name__=="__main__":
    a=sys.argv[1:]
    if a==["lock"]:
        assert not any((RAW/str(s)).exists() for s in SEEDS)
        save(OUT/"training-lock.json",dict(plan=plan(),locked=now()))
        print(locked())
    elif a==["check"]:
        verify()
    elif len(a)==2 and a[0]=="train" and 1<=int(a[1])<=6:
        locked()
        with ProcessPoolExecutor(max_workers=int(a[1])) as jobs:
            for msg in jobs.map(run,SEEDS):
                print(msg,flush=True)
        verify()
    else:
        raise SystemExit("fit.py lock | train N | check")

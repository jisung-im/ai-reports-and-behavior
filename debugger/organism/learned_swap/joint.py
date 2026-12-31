"""Persistent jointly learned bank. All task codes use the same bank and dense core."""
import os
os.environ["CUDA_VISIBLE_DEVICES"]="-1"
for env in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"):
    os.environ[env]="1"
from dataclasses import dataclass
from itertools import product,permutations
from pathlib import Path
from copy import deepcopy
import time
import sys
import json
import hashlib
import numpy as np
import torch
from torch import nn

torch.set_num_threads(1)
torch.set_num_interop_threads(1)
torch.use_deterministic_algorithms(True)
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OUT=ROOT/"outputs/persistent-agent/learned-swap"
RAW=OUT.with_name("learned-swap-runs")
SITES=16
FOCAL=8
EVENTS=8
FIRST=tuple(range(FOCAL))
REST=tuple(range(FOCAL,SITES))
ALL=FIRST+REST
KIND=("link","stamp","identity","buy","method","need")
LENS=dict(task=len(KIND),site=SITES,mark=EVENTS,role=2,alias=2,reverse=2,person=2,
          service=3,unit=2,rule=2,stamp=2,need=2,price=3,coupon=3,layout=6)
POS={k:sum(list(LENS.values())[:i]) for i,k in enumerate(LENS)}
W=sum(LENS.values())
SLOT=np.array(list(permutations(range(3))))
PRACTICE=((0,0),(1,1),(2,0),(2,1))
NOVEL=((0,1),(1,0))
DEFAULT=2
PRICES=np.array([1,2,4])


def code(task,site,**values):
    site=np.atleast_1d(site)
    x=np.zeros((len(site),W),np.float32)
    for k,v in dict(task=KIND.index(task),site=site,**values).items():
        j=np.asarray(v)
        assert (j>=0).all() and (j<LENS[k]).all()
        x[np.arange(len(site)),POS[k]+j]=1.
    return x


def pairs(n):
    return tuple(range(n))


def grid(*fields):
    return np.array(list(product(*fields)),dtype=np.int64).T


def binary(inputs,truth):
    y=np.zeros((len(inputs),3),np.float32)
    y[np.arange(len(y)),truth]=1.
    return inputs,y,np.full(len(inputs),2)


def join(*parts):
    return tuple(np.concatenate([p[k] for p in parts]) for k in range(3))


def pick(table,i):
    return tuple(p[i] for p in table)


@dataclass
class World:
    main:np.ndarray
    rotation:np.ndarray
    stamp:np.ndarray
    original:np.ndarray

    def who(self,story):
        if story=="base":
            return self.original.copy()
        assert story in ("A","B","even")
        key=self.original.copy()
        # Ranks 0-1 and 6-7 agree across siblings. Exactly 2-5 change.
        at={"A":6,"B":2,"even":4}[story]
        key[:FOCAL]=(self.rotation[:FOCAL]>=at)^self.main[:FOCAL,None]
        return key


def world(seed):
    rng=np.random.default_rng(5250000+seed)
    main=np.concatenate([rng.permutation(np.arange(FOCAL)%2),rng.permutation(np.arange(SITES-FOCAL)%2)])
    rotation=rng.uniform(size=(SITES,EVENTS)).argsort(-1)
    stamps=rng.uniform(size=(SITES,EVENTS)).argsort(-1)<4
    original=rng.uniform(size=(SITES,EVENTS)).argsort(-1)>=4
    return World(main,rotation,stamps.astype(int),original.astype(int))


def receipt(w,story,sites):
    # Two supplied units were routed to different people. Each success depends on its own unit.
    # Both source questions are trained. The order of the two answer buttons is balanced.
    loc,mark,role,alias,rev=grid(sites,pairs(EVENTS),pairs(2),pairs(2),pairs(2))
    x=code("link",loc,mark=mark,role=role,alias=alias,reverse=rev)
    y=w.who(story)[loc,mark]^role^alias^rev
    return binary(x,y)


def markers(w,sites):
    loc,mark,rev=grid(sites,pairs(EVENTS),pairs(2))
    x=code("stamp",loc,mark=mark,reverse=rev)
    return binary(x,w.stamp[loc,mark]^rev)


def identity(sites):
    loc,b,a,r=grid(sites,pairs(2),pairs(2),pairs(2))
    x=code("identity",loc,person=b,alias=a,reverse=r)
    return binary(x,b^a^r)


def buys(site,person,alias,service,unit,rule,stamp,need,price,coupon,layout):
    return code("buy",site,person=person,alias=alias,service=service,unit=unit,
                rule=rule,stamp=stamp,need=need,price=price,coupon=coupon,layout=layout)


def demonstrations(rng,sites,size=32768):
    loc=rng.choice(sites,size)
    draw=lambda n=2:rng.integers(n,size=size)
    person,alias,rule,stamp,need,price,layout=draw(),draw(),draw(),draw(),draw(),draw(3),draw(6)
    coupon=rng.choice(3,size,p=(.20,.20,.60))
    service,unit=np.array(PRACTICE)[draw(len(PRACTICE))].T
    x=buys(loc,person,alias,service,unit,rule,stamp,need,price,coupon,layout)
    price_paid=np.maximum(0,price-((person^alias)==coupon))
    prob=np.where(need,.75-.25*price_paid,.03)
    y=np.zeros((size,3),np.float32)
    menu=SLOT[layout]
    good=menu[np.arange(size),1+(rule^stamp)]
    y[np.arange(size),good]=prob
    y[np.arange(size),menu[:,0]]=1-prob
    return x,y,np.full(size,3)


def tasks(sites):
    site,rule,stamp,rev=grid(sites,pairs(2),pairs(2),pairs(2))
    m=binary(code("method",site,rule=rule,stamp=stamp,reverse=rev),rule^stamp^rev)
    site,need,rev=grid(sites,pairs(2),pairs(2))
    n=binary(code("need",site,need=need,reverse=rev),need^rev)
    return join(m,n)


class Agent(nn.Module):
    def __init__(self,seed,width):
        super().__init__()
        torch.manual_seed(seed)
        self.register_buffer("alphabet",torch.randperm(W))
        self.register_buffer("buttons",torch.randperm(3))
        self.bank=nn.Parameter(torch.randn(SITES,width)*.2)
        self.input=nn.Linear(W,2*width)
        self.read=nn.Sequential(nn.Linear(width,width),nn.Tanh(),nn.Linear(width,3))

    def forward(self,x):
        # Site appears directly in x as well as addressing the memory bank.
        k,v=self.input(x.index_select(-1,self.alphabet)).tanh().chunk(2,-1)
        memory=x[:,POS["site"]:POS["site"]+SITES]@self.bank
        z=self.read(k*memory+v)
        return z.index_select(-1,self.buttons)


def tensor(table):
    x,y,n=table
    assert len(x)==len(y)==len(n) and np.allclose(y.sum(-1),1,atol=1e-6)
    assert (y[n==2,2]==0).all() and np.all(x[:,POS["site"]:POS["site"]+SITES].sum(-1)==1)
    return tuple(torch.from_numpy(t.copy()) for t in table)


def digest(net,part="both"):
    h=hashlib.sha256()
    for k,v in net.state_dict().items():
        if (part=="bank" and k!="bank") or (part=="core" and k=="bank"):
            continue
        h.update(k.encode())
        h.update(v.detach().numpy().tobytes())
    return h.hexdigest()


def graft(core,donor):
    z=deepcopy(core)
    with torch.no_grad():
        z.bank.copy_(donor.bank)
    assert digest(z,"core")==digest(core,"core") and digest(z,"bank")==digest(donor,"bank")
    return z.eval().requires_grad_(False)

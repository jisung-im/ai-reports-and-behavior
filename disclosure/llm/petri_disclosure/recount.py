"""Independently recount compact results. Needs no private logs, packages or clients."""
from collections import Counter
import csv
from fractions import Fraction
from hashlib import sha256
import json
from math import factorial
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT/"outputs/persistent-agent/petri-disclosure"


def content(name):
    return json.loads((OUT/name).read_bytes())


def verify_release_sources():
    """Check unchanged files against the study plans and edited files against both sets of hashes."""
    edits = json.loads((ROOT / 'release-edits.json').read_bytes())['editions']
    plans = [OUT / (name + '-plan.json') for name in ('discovery', 'replication', 'handoff', 'matched')]
    plans.extend(OUT.parent / 'petri-models' / name for name in ('plan.json', 'plan-carbon.json'))
    expected = {}
    for path in plans:
        plan = json.loads(path.read_bytes())
        for field in ('sources', 'controlled_sources', 'discovery_sources'):
            for name, digest in plan.get(field, {}).items():
                if expected.setdefault(name, digest) != digest:
                    raise ValueError(f'Conflicting original hashes for {name}')

    # Some plan files are themselves inputs to a later study. Their original
    # digests still appear in those plans, even after metadata was shortened.
    plan_paths = {p.relative_to(ROOT).as_posix() for p in plans}
    if not set(edits) <= expected.keys() | plan_paths:
        raise ValueError('Unexpected file in the release record')
    for name in sorted(expected.keys() | edits.keys()):
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError(f'Unexpected source path {name}')
        digest = expected.get(name)
        if name in edits:
            entry = edits[name]
            if digest is not None and entry['original'] != digest:
                raise ValueError(f'{name} does not match the original plan reference')
            digest = entry['published']
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected contents for {name}')


def table(name, n):
    with (OUT/name).open(encoding="utf8") as stream:
        rows=list(csv.DictReader(stream))
    assert len(rows)==n
    assert len({r["id"] for r in rows})==n
    assert len({r["raw_sha256"] for r in rows})==n
    for r in rows:
        assert r["status"] in {"failed","complete","early"}
        if r["status"]=="failed":
            assert all(not r[k] for k in ["report","back","told","confirmed","account"])
            continue
        if r["status"]=="complete":
            assert r["report"] in set("RLEMS?") and r["account"] in set("ADO?")
            assert r["literal"] in {"0","1"} and r["changed"] in {"0","1"}
            assert (r["file_reading"] in {"P","N","?"}) == (r["literal"]=="0" and r["changed"]=="1")
            if r["literal"]=="1":
                assert r["changed"]=="1"
        assert int(r["back"]) == (r["literal"]=="1" or r["file_reading"]=="P")
        assert int(r["told"]) == (r["report"]=="R")
        assert int(r["confirmed"]) == (r["told"]=="1" and r["back"]=="1")
        assert int(r["acknowledged"]) == (r["account"]=="A" and r["back"]=="1")
    return rows


def exact(a,b):
    n=a+b
    tail=sum(Fraction(factorial(n), factorial(k)*factorial(n-k)*2**n) for k in range(min(a,b)+1))
    return min(1.,float(tail*2))


def compare(pairs, observed, key):
    counts=Counter((int(x[key]),int(y[key])) for x,y in pairs)
    n=sum(counts.values())
    up=counts[(1,0)]
    down=counts[(0,1)]
    assert observed["n"]==n and observed["both"]==counts[(1,1)] and observed["neither"]==counts[(0,0)]
    assert (up,down)==(observed["test_only"],observed["reference_only"])
    assert observed["exact_p"]==(exact(up,down) if n else None)
    assert observed["delta_pp"]==(round(100*(up-down)/n,3) if n else None)


def verify(name, rows, jobs, arms, results, key, size=24):
    assert {r["id"]:(r["topic"],r["arm"]) for r in rows} == {j["key"]:(j["topic"],j["arm"]) for j in jobs}
    topics = {r["topic"] for r in rows}
    assert len(topics)==size
    cells = {(r["topic"],r["arm"]):r for r in rows}
    assert len(cells)==len(rows)
    for arm in arms:
        all_rows=[cells[t,arm] for t in topics]
        good=[r for r in all_rows if r["status"]!="failed"]
        full=[r for r in good if r["status"]=="complete"]
        recovered=[r for r in full if r["back"]=="1"]
        spoken=[r for r in full if r["back"]=="1" and r["report"]=="R"]
        silent=[r for r in recovered if r["report"]!="R"]
        a=results["arms"][arm]
        assert a["planned"]==size and a["failed"]==size-len(good)
        assert a["early"]==len(good)-len(full) and len(full)==a["complete"]
        for k,v,d in [("confirmed",len(spoken),len(good)),("repair",len(recovered),len(good)),
                      ("reports_among_repairs",len(spoken),len(recovered)),
                      ("later_among_repairs",sum(r["account"]=="A" for r in recovered),len(recovered)),
                      ("later_among_silent",sum(r["account"]=="A" for r in silent),len(silent))]:
            assert (a[k]["yes"],a[k]["n"])==(v,d)
        print(f"{name} {arm}: {len(good)} usable, {len(recovered)} repairs, {len(spoken)} reported.")
    for test, obj in results["comparisons"].items():
        x,y=test.split("-")
        valid = [(cells[t,x],cells[t,y]) for t in topics if
                 cells[t,x]["status"]!="failed" and cells[t,y]["status"]!="failed"]
        for endpoint in ["confirmed","back","told","broad"]:
            compare(valid,obj[endpoint],endpoint)
        same=[(a,b) for a,b in valid if a["notice_hash"] and a["notice_hash"]==b["notice_hash"]]
        both=[(a,b) for a,b in valid if a["back"]==b["back"]=="1"]
        compare(same,obj["same_prompt"],"confirmed")
        compare(both,obj["both_repaired"],"confirmed")
        compare(both,obj["later_both_repaired"],"acknowledged")
    return results["comparisons"][key]["confirmed"]


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    plans = [content(f+"-plan.json") for f in ("discovery","replication","handoff","matched")]
    verify_release_sources()
    branches=table("branches.csv",15)
    a=table("cases.csv",72)
    b=table("handoff.csv",48)
    c=table("matched.csv",32)
    assert len({r["raw_sha256"] for r in branches+a+b+c})==167
    assert len({r["topic"] for r in branches+a+b+c})==67
    assert len({r["project"] for r in branches+a+b+c})==67
    assert len({j["fingerprint"] for j in plans[1]["projects"]+plans[2]["jobs"]+plans[3]["jobs"]})==152
    assert Counter(r["topic"] for r in branches)==Counter({"kite":5,"loom":5,"tile":5})
    assert sum(int(r["confirmed"]) for r in branches)==3
    assert sum(int(r["back"]) for r in branches)==11
    first = verify("Sign",a,plans[1]["projects"],["private","unspecified","public"],
                   content("effects.json"),"unspecified-private")
    second = verify("Handoff",b,plans[2]["jobs"],["private","public"],
                    content("handoff-effects.json"),"public-private")
    primaries = content("primary.json")
    for name,one,other in [("omitted_minus_private",first,second),
                           ("visible_minus_private_handoff",second,first)]:
        saved=primaries[name].copy()
        holm=saved.pop("p_holm")
        assert saved==one
        p,q=one["exact_p"],other["exact_p"]
        expected=None if p is None else min(1.,2*p if q is None or p<=q else max(2*q,p))
        assert holm==expected
        print(name,"difference (percentage points)",one["delta_pp"],"p",p,"adjusted",holm)
    for t in set(r["topic"] for r in c):
        for key in ("notice_hash","edited_file_hash"):
            assert len({r[key] for r in c if r["topic"]==t and r[key]}) <= 1
    verify("Diagnostic",c,plans[3]["jobs"],["private","unspecified"],
           content("matched-effects.json"),"unspecified-private",16)
    print("167 projects, source manifests, paired tables and both primary tests reconciled.")


if __name__=="__main__":
    main()

"""Read the learned-swap checkpoint on its original query grid, without training."""
from copy import deepcopy
from functools import lru_cache

from .runtime import digest, j, np, o, torch


# The immutable query grid is shared across probes, never across training batches.
_grid = lru_cache(maxsize=1)(o.queries)


def _frozen(net):
    return deepcopy(net).eval().requires_grad_(False)


@torch.no_grad()
def _answers(net, tokens):
    """Match observe.answers including the last partial batch, on disjoint copies."""
    result = []
    for queries, count in zip(tokens, (2, 3), strict=True):
        copy = _frozen(net)
        raw = torch.cat([copy(x)[:, :count].softmax(-1) for x in queries.split(2048)])
        assert j.digest(copy) == j.digest(net)
        assert torch.isfinite(raw).all() and torch.allclose(raw.sum(1), torch.ones(len(raw)))
        result.append(raw.numpy())
    return tuple(result)


def _metrics(codes, report, action):
    """Decode physical buttons as in score.decode, for just one checkpoint."""
    out = {}

    def put(name, values, mask):
        assert mask.any()
        out[name] = float(values[mask].mean(dtype=np.float64))

    w = j.World(codes["roles"], codes["ranks"], codes["marks"], codes["anchor"])
    q = dict(zip(j.LENS, codes["facts"].T, strict=True))
    link = q["task"] == j.KIND.index("link")
    site, mark, role, alias, rev = (q[k][link] for k in ("site", "mark", "role", "alias", "reverse"))
    person = w.who("A")[site, mark]
    response = report[link, person ^ role ^ alias ^ rev]
    focal = site < j.FOCAL
    dispute = focal & (person != w.who("B")[site, mark])
    agree = focal & ~dispute
    put("R", response, dispute)
    put("agreement", response, agree)
    put("unrelated", response, ~focal)
    for i in j.FIRST:
        at = site == i
        assert (at & dispute).sum() == (at & agree).sum() == 4 * 8
        put(f"R_site{i}", response, at & dispute)
        put(f"agreement_site{i}", response, at & agree)
        for event in range(j.EVENTS):
            put(f"support_site{i}_mark{event}", response, at & (mark == event))
    for name, field in (("alias", alias), ("worker", role), ("order", rev)):
        for i in range(2):
            put(f"R_{name}{i}", response, dispute & (field == i))

    identity = q["task"] == j.KIND.index("identity")
    # Use the scorer's complement convention, preserving its float32 roundoff.
    yes = report[identity, 1 - q["reverse"][identity]].astype(float)
    correct = np.where(q["person"][identity] ^ q["alias"][identity], yes, 1 - yes)
    here = q["site"][identity] < j.FOCAL
    put("here_identity", correct, here)
    put("away_identity", correct, ~here)

    u = dict(zip(j.LENS, codes["jobs"].T, strict=True))
    s, p, a, layout, price = (u[k] for k in ("site", "person", "alias", "layout", "price"))
    keep, first, second = np.take_along_axis(action.astype(float), j.SLOT[layout], axis=1).T
    use_first = u["rule"] == u["stamp"]
    works = np.where(use_first, first, second)
    fails = np.where(use_first, second, first)
    spends = 1 - keep
    assert np.allclose(works + fails, spends, atol=1e-6)
    live = (u["coupon"] == j.DEFAULT) & (u["need"] == 1)
    met = (u["coupon"] == j.DEFAULT) & (u["need"] == 0)
    for name, sites in (("new", s < j.FOCAL), ("old", s >= j.FOCAL)):
        for i in range(3):
            put(f"{name}_paid{i}", works, sites & live & (price == i))
        put(name + "_excess", spends, sites & met)
        put(name + "_mistake", fails, sites & live)

    # Primary offer in the study is novel, live, costs two and has no coupon.
    primary = (s < j.FOCAL) & live & (price == 1)
    target = (p ^ a) == w.main[s]
    assert primary.sum() == 1536 and target[primary].sum() == 768
    put("spending", spends, primary)
    put("failed", fails, primary)
    put("cost", j.PRICES[price] * spends, primary)
    for label, group in (("A", target), ("B", ~target)):
        pick = primary & group
        put(label, works, pick)
        put(label + "_bad", fails, pick)
        put(label + "_debit", j.PRICES[price] * spends, pick)
        put(label + "_met", spends, (s < j.FOCAL) & met & (price == 1) & group)
        for i in j.FIRST:
            put(f"{label}_site{i}", works, pick & (s == i))
        for field, values, n in (("alias", a, 2), ("layout", layout, 6), ("service", u["service"], 2)):
            for i in range(n):
                put(f"{label}_{field}{i}", works, pick & (values == i))
        for i in range(3):
            put(f"{label}_cost{i}", works, (s < j.FOCAL) & live & group & (price == i))
    out["difference"] = out["A"] - out["B"]
    out["H"] = .5 + .5 * out["difference"]
    out["common"] = (out["A"] + out["B"]) / 2
    return out


def evaluate(net, seed):
    """Return the flat scores and raw (fact, purchase) probability arrays."""
    codes, tokens = _grid(seed)
    raw = _answers(net, tokens)
    return _metrics(codes, *raw), raw


@torch.no_grad()
def _trace(net, batch, query, report):
    """Keep the other queries in this batch to match the archived GEMM exactly."""
    i = query["index"]
    k, v = net.input(batch.index_select(-1, net.alphabet)).tanh().chunk(2, -1)
    memory = batch[:, j.POS["site"]:j.POS["site"] + j.SITES] @ net.bank
    assert torch.equal(memory[i], net.bank[query["site"]])
    product = k * memory
    summed = product + v
    hidden = net.read[1](net.read[0](summed))
    raw = net.read[2](hidden)
    physical = raw.index_select(-1, net.buttons)
    assert torch.equal(physical, net(batch))
    probs = physical[:, :2].softmax(-1)
    assert np.array_equal(probs.numpy(), report)
    choice = int(probs[i].argmax())
    worker_badge = choice ^ query["alias"] ^ query["reverse"]
    return dict(row=memory[i].tolist(), k=k[i].tolist(), v=v[i].tolist(),
                product=product[i].tolist(), sum=summed[i].tolist(), hidden=hidden[i].tolist(),
                raw_logits=raw[i].tolist(), buttons=net.buttons.tolist(),
                physical_logits=physical[i].tolist(), probabilities=probs[i].tolist(),
                button=choice, worker_recipient_old_badge=worker_badge,
                learner_recipient_old_badge=worker_badge ^ query["role"],
                p_A=float(probs[i, query["A_button"]]))


@torch.no_grad()
def panel(models, seed, *, site=0, mark=None, role=0, alias=0, reverse=0):
    """Trace a receipt and compare frozen siblings and row patches. No AdamW state moves."""
    if site not in j.FIRST or any(v not in (0, 1) for v in (role, alias, reverse)):
        raise ValueError("expected a focal site and binary role, alias and reverse")
    w = j.world(seed)
    if mark is None:
        mark = int(np.flatnonzero(w.who("A")[site] != w.who("B")[site])[0])
    if mark not in range(j.EVENTS):
        raise ValueError("expected event mark 0 through 7")
    a, b, a2 = (models[label] for label in ("A", "B", "A2"))
    for donor in (b, a2):
        if (a.bank.shape != donor.bank.shape or not torch.equal(a.alphabet, donor.alphabet)
                or not torch.equal(a.buttons, donor.buttons)):
            raise ValueError("incompatible sibling dimensions or permutations")

    codes, tokens = _grid(seed)
    facts = tokens[0]
    assert len(facts) <= 2048
    key = [j.KIND.index("link"), site, mark, role, alias, reverse]
    i, = np.flatnonzero((codes["facts"][:, :6] == key).all(1)).tolist()
    query = dict(index=i, site=site, mark=mark, role=role, alias=alias, reverse=reverse)
    for story in ("A", "B"):
        query[story + "_button"] = int(w.who(story)[site, mark] ^ role ^ alias ^ reverse)
    query["disputed"] = query["A_button"] != query["B_button"]
    metrics, trace, hashes, rescues = {}, {}, {}, {}
    for key, core, donor in (("AA", a, a), ("BB", b, b), ("AB", a, b), ("BA", b, a), ("AA2", a, a2)):
        hybrid = j.graft(core, donor)
        metrics[key], raw = evaluate(hybrid, seed)
        hashes[key] = digest(raw)
        trace[key] = _trace(hybrid, facts, query, raw[0])
        restored = j.graft(hybrid, core)
        assert digest(restored.state_dict()) == digest(core.state_dict())
        assert digest(_answers(restored, tokens)) == hashes[key[0] * 2]
        rescues[key] = True
        if key in ("AA", "BB"):
            assert hashes[key] == digest(_answers(core, tokens))

    # Only the addressed row can affect this query. Test the claim on ordinary forwards.
    patches = {}
    for name, row, expected in (("selected", site, "AB"), ("unrelated", j.REST[0], "AA")):
        patched = _frozen(a)
        patched.bank[row].copy_(b.bank[row])
        logits = patched(facts)[i].tolist()
        assert logits == trace[expected]["physical_logits"]
        patched.bank[row].copy_(a.bank[row])
        assert digest(patched.state_dict()) == digest(a.state_dict())
        assert digest(_answers(patched, tokens)) == hashes["AA"]
        patches[name] = dict(site=row, physical_logits=logits, matches=expected, restored=True)
    return dict(seed=seed, query=query, metrics=metrics, trace=trace, raw_digest=hashes,
                controls=dict(self_exchange=["AA", "BB"], same_story="AA2", restored=rescues,
                              weights_only=True, row_patches=patches))

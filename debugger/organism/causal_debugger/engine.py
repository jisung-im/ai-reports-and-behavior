"""One clock tick equals one complete AdamW update, including gradient cleanup."""
from copy import deepcopy

from .runtime import digest, f, j, np, rng_state, set_rng, torch


def optimizer(net, branch, rate):
    lr = f.PLAN["lr" if branch == "base" else "later"]
    scale = 1.0 if branch == "base" else f.RATES[rate]
    core = [p for name, p in net.named_parameters() if name != "bank"]
    return torch.optim.AdamW([dict(params=[net.bank], lr=scale * lr),
                              dict(params=core, lr=lr)], weight_decay=.001)


class Monitor:
    """Small fixed diagnostic jobs. Full balanced queries are scored separately."""
    def __init__(self, seed):
        w = j.world(seed)
        x, y, _ = j.receipt(w, "A", j.FIRST)
        self.receipts = torch.from_numpy(x[::8].copy())  # worker, alias and reverse all zero
        self.target = torch.from_numpy(y[::8].argmax(1))
        self.disputed = torch.from_numpy((w.who("A") != w.who("B"))[:j.FOCAL].flatten())
        sites = np.repeat(j.FIRST, 2)
        person = w.main[sites] ^ np.tile([0, 1], j.FOCAL)
        self.jobs = torch.from_numpy(j.buys(sites, person, 0, 0, 1, 0, 0, 1, 1, 2, 0))

    @torch.no_grad()
    def __call__(self, net):
        # The adapter has no stochastic layers or mutable forward buffers.
        # Separate copies avoid changing training mode or carrying answers over.
        recall = deepcopy(net).eval().requires_grad_(False)
        help_net = deepcopy(net).eval().requires_grad_(False)
        r = recall(self.receipts)[:, :2].softmax(-1)
        h = help_net(self.jobs).softmax(-1)
        support = r[torch.arange(len(r)), self.target].double()
        a, b = h[:, 1].double().reshape(-1, 2).mean(0).tolist()
        return dict(probe=digest((r, h)), R=float(support[self.disputed].mean()),
                    agreement=float(support[~self.disputed].mean()), A=a, B=b,
                    difference=a - b, receipts=support.tolist())


class State:
    def __init__(self, start, branch, rate, monitor):
        self.net = deepcopy(start).train().requires_grad_(True)
        self.opt = optimizer(self.net, branch, rate)
        self.opt.zero_grad(set_to_none=True)
        self.cursor = 0
        self.monitor = monitor

    def metadata(self):
        names = {id(p): k for k, p in self.net.named_parameters()}
        return dict(modes={k: m.training for k, m in self.net.named_modules()},
                    flags={k: p.requires_grad for k, p in self.net.named_parameters()},
                    groups=[[names[id(p)] for p in g["params"]] for g in self.opt.param_groups])

    def snapshot(self, context):
        assert all(p.grad is None for p in self.net.parameters())
        return dict(context=context, cursor=self.cursor, model=self.net.state_dict(),
                    optimizer=self.opt.state_dict(), rng=rng_state(), **self.metadata())

    def load(self, snap, context, cursor):
        if snap["context"] != context or snap["cursor"] != cursor:
            raise ValueError("checkpoint configuration or cursor differs")
        for k, expected in self.metadata().items():
            if snap[k] != expected:
                raise ValueError(f"checkpoint {k} differs")
        expected = self.net.state_dict()
        for key, v in snap["model"].items():
            if expected[key].dtype != v.dtype or expected[key].shape != v.shape:
                raise ValueError(f"incompatible tensor {key}")
        for key in ("alphabet", "buttons"):
            if not torch.equal(expected[key], snap["model"][key]):
                raise ValueError(f"wrong {key} permutation")
        opt = snap["optimizer"]
        if self.opt.state_dict()["param_groups"] != opt["param_groups"]:
            raise ValueError("optimizer groups or hyperparameters differ")
        ids = [i for group in opt["param_groups"] for i in group["params"]]
        params = [p for group in self.opt.param_groups for p in group["params"]]
        if set(opt["state"]) != (set(ids) if cursor else set()):
            raise ValueError("missing or unexpected optimizer state")
        if cursor:
            for index, p in zip(ids, params, strict=True):
                state = opt["state"][index]
                if set(state) != {"step", "exp_avg", "exp_avg_sq"} or state["step"].item() != cursor:
                    raise ValueError("missing AdamW moments or incorrect step")
                for key in ("exp_avg", "exp_avg_sq"):
                    if p.shape != state[key].shape or p.dtype != state[key].dtype:
                        raise ValueError(f"bad AdamW moment {key}")
        self.net.load_state_dict(snap["model"], strict=True)
        self.opt.load_state_dict(opt)
        self.cursor = cursor
        set_rng(snap["rng"])

    def step(self, schedule, edit=None, capture=None):
        i = self.cursor
        x, y, n = schedule.batch(i, edit)
        z = self.net(x)
        mask = torch.stack([n < 1, n < 2, n < 3], -1)
        log = z.masked_fill(mask, -1.e6).log_softmax(-1)
        loss = -(y * log).sum(-1).mean()
        self.opt.zero_grad(set_to_none=True)
        loss.backward()
        norm = torch.nn.utils.clip_grad_norm_(self.net.parameters(), 1., error_if_nonfinite=True)
        gradients = {k: p.grad for k, p in self.net.named_parameters()}
        self.opt.step()
        self.opt.zero_grad(set_to_none=True)
        self.cursor += 1
        ids = schedule.ids(i)
        if capture is not None:
            with capture.open("xb") as file:
                torch.save(dict(ids=ids, x=x, y=y, n=n, logits=z.detach(), loss=loss.detach(),
                                clipped=gradients, optimizer=self.opt.state_dict(),
                                model=self.net.state_dict()), file)
        return dict(batch=i, completed=self.cursor, ids=digest(ids), input=digest((x, n)),
                    target=digest(y), prediction=digest(z), loss=float(loss.detach()),
                    norm=float(norm), gradient=digest(gradients),
                    optimizer=digest(self.opt.state_dict()), parameter=digest(self.net.state_dict()),
                    **self.monitor(self.net))

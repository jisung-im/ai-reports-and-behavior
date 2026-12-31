"""Run the study's own trainer, optionally witnessing its actual update sequence."""
from unittest.mock import patch

from .runtime import digest, f, j, train
from torch.nn.modules.module import register_module_forward_hook
from torch.optim.optimizer import register_optimizer_step_post_hook


def reference(start, seed, branch, steps, rate, *, observe=False):
    """Return the frozen net, original fit statistics and optional update digests.

    Run observed fits in the isolated, single-threaded debugger process. The
    temporary hooks are process-wide and removed even if training raises.
    """
    if branch not in ("base", *f.BRANCHES) or rate not in f.RATES:
        raise ValueError(f"Unknown reference branch or rate: {branch}, {rate}")
    common = branch == "base"
    streams = train.tables(seed, j.world(seed), branch.removesuffix("2"))
    args = (start, streams, seed + (6700000 if common else 6800000), steps,
            f.PLAN["lr" if common else "later"], int(branch.endswith("2")),
            1.0 if common else f.RATES[rate])
    if not observe:
        net, stats = train.fit(*args)
        return net, stats, []

    original_draw = train.draw
    draws, rows = [], []
    model = prediction = None

    def draw(*args, **kwargs):
        indices = original_draw(*args, **kwargs)
        draws.append(indices)
        return indices

    def forward(module, inputs, output):
        nonlocal model, prediction
        if isinstance(module, j.Agent):
            assert prediction is None
            model, prediction = module, digest(output.detach())

    def after_step(opt, args, kwargs):
        nonlocal prediction
        assert prediction is not None and opt.param_groups[0]["params"][0] is model.bank
        i = len(rows)
        rows.append(dict(
            ids=digest([indices[i] for indices in draws]),
            prediction=prediction,
            gradient=digest({k: p.grad for k, p in model.named_parameters()}),
            parameter=digest(model.state_dict()),
            optimizer=digest(opt.state_dict()),
        ))
        prediction = None

    with (patch.object(train, "draw", draw),
          register_module_forward_hook(forward),
          register_optimizer_step_post_hook(after_step)):
        net, stats = train.fit(*args)
    assert len(draws) == 4 and len(rows) == steps and net is model
    return net, stats, rows

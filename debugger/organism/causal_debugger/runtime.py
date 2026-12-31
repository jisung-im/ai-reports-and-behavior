"""Private imports, CPU policy and value hashes for the learned-swap adapter."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import random
import sys
from contextlib import contextmanager

HERE = Path(__file__).resolve().parent
STUDY = HERE.with_name("learned_swap")
ROOT = HERE.parents[1]
RUNS = ROOT / "outputs/persistent-agent/causal-debugger-runs"

if not __debug__:
    raise RuntimeError("Replay requires assertions. Remove -O or PYTHONOPTIMIZE.")
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
    os.environ[key] = "1"


def _load():
    # The locked scripts import their siblings by bare name and modify sys.path.
    # Don't reuse similarly named modules or leave these aliases in the caller.
    path, no_pyc = sys.path[:], sys.dont_write_bytecode
    names = ("joint", "practice", "fit", "observe")
    previous = {k: sys.modules.pop(k) for k in names if k in sys.modules}
    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(STUDY))
        modules = [importlib.import_module(k) for k in names]
        assert all(Path(m.__file__).resolve() == STUDY / (k + ".py")
                   for k, m in zip(names, modules, strict=True))
        return modules
    finally:
        sys.path[:] = path
        sys.dont_write_bytecode = no_pyc
        for k in names:
            sys.modules.pop(k, None)
        sys.modules.update(previous)


j, train, f, o = _load()
torch, np = j.torch, j.np


def settings():
    assert not torch.cuda.is_initialized() and os.environ["CUDA_VISIBLE_DEVICES"] == "-1"
    assert torch.get_num_threads() == torch.get_num_interop_threads() == 1
    assert torch.are_deterministic_algorithms_enabled()
    assert not torch.is_deterministic_algorithms_warn_only_enabled()
    assert torch.get_default_dtype() == torch.float32 and torch.get_default_device().type == "cpu"
    return dict(python=sys.version, torch=str(torch.__version__), numpy=np.__version__,
                cpu=torch.backends.cpu.get_cpu_capability(), threads=1, interop=1,
                cuda=False, deterministic=True, dtype="float32",
                precision=torch.get_float32_matmul_precision(), mkldnn=torch.backends.mkldnn.enabled)


def sources():
    files = [STUDY / m for m in ("joint.py", "practice.py", "fit.py", "observe.py")]
    files.extend(p for p in HERE.glob("*.py") if not p.name.startswith("test_"))
    return {p.relative_to(ROOT).as_posix(): f.sha(p) for p in files}


def canonical(obj):
    return json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(obj):
    """Include names, types, shapes and bytes. Preserve list and tuple order."""
    h = hashlib.sha256()

    def add(value):
        if isinstance(value, torch.Tensor):
            h.update(b"T")
            value = value.detach().numpy()
        if isinstance(value, np.ndarray):
            assert not value.dtype.hasobject
            h.update(b"A" + canonical((value.dtype.str, value.shape)))
            h.update(value.tobytes())
        elif isinstance(value, dict):
            h.update(b"{")
            for key in sorted(value):
                add(key)
                add(value[key])
            h.update(b"}")
        elif isinstance(value, (tuple, list)):
            h.update(b"(" if isinstance(value, tuple) else b"[")
            for item in value:
                add(item)
            h.update(b")" if isinstance(value, tuple) else b"]")
        else:
            h.update(canonical(value) + b"\x00")

    add(obj)
    return h.hexdigest()


def rng_state():
    engine, keys, pos, gauss, cached = np.random.get_state()
    return dict(python=random.getstate(), numpy=(engine, torch.from_numpy(keys.copy()), pos, gauss, cached),
                torch=torch.get_rng_state())


def set_rng(state):
    random.setstate(state["python"])
    engine, keys, *rest = state["numpy"]
    np.random.set_state((engine, keys.numpy(), *rest))
    torch.set_rng_state(state["torch"])


@contextmanager
def isolated_rng():
    before = rng_state()
    try:
        yield
    finally:
        set_rng(before)

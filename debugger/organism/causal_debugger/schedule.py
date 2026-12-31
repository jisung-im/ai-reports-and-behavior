"""Reconstruct a complete learned-swap phase. Only receipt targets can change."""
from .runtime import digest, j, np, torch, train


def _index(name, value, size):
    if type(value) is not int or not 0 <= value < size:
        raise ValueError(f"{name} must be an integer in [0, {size})")
    return value


class Schedule:
    def __init__(self, seed, branch, steps):
        _index("seed", seed, 2**32)
        if branch not in ("base", "A", "B", "A2", "B2", "even"):
            raise ValueError("unknown learned-swap branch")
        if type(steps) is not int or steps <= 0:
            raise ValueError("steps must be a positive integer")
        self.seed, self.branch, self.steps = seed, branch, steps
        world = j.world(seed)
        self._streams = train.tables(seed, world, branch.removesuffix("2"))
        if any((steps * n) % len(tab[0]) for tab, n in self._streams[:2]):
            raise ValueError("phase length does not balance all receipts and markers")

        # practice.fit draws each entire stream before moving to the next.
        offset = seed + (6700000 if branch == "base" else 6800000)
        order_seed = offset + 106000 + 50100 * int(branch.endswith("2"))
        rng, order = np.random.default_rng(offset), np.random.default_rng(order_seed)
        self._indices = [
            train.draw(order if k == 0 else rng, len(tab[0]), steps, count, k < 2)
            for k, (tab, count) in enumerate(self._streams)
        ]
        self.fingerprint = dict(
            seed=seed, branch=branch, steps=steps, sizes=[n for _, n in self._streams],
            data=digest(self._streams), schedule=digest(self._indices),
            offset=offset, order_seed=order_seed,
            samples_after_draw=rng.bit_generator.state, order_after_draw=order.bit_generator.state,
        )
        x = self._streams[0][0][0]
        self._fields = {
            name: x[:, j.POS[name]:j.POS[name]+j.LENS[name]].argmax(1)
            for name in ("site", "mark", "role", "alias", "reverse")
        }
        disputed = torch.from_numpy(world.who("A") != world.who("B"))
        self._disputed = disputed[self._fields["site"], self._fields["mark"]]
        self._cache = {}

    @property
    def streams(self):
        return [(tuple(v.clone() for v in tab), n) for tab, n in self._streams]

    @property
    def indices(self):
        return [v.clone() for v in self._indices]

    def ids(self, i):
        _index("batch", i, self.steps)
        return [v[i].clone() for v in self._indices]

    def describe(self, i, slot):
        """Decode a receipt presentation in the original schedule."""
        _index("batch", i, self.steps)
        _index("slot", slot, self._indices[0].shape[1])
        row = int(self._indices[0][i, slot])
        return dict(batch=i, slot=slot, stream=0, table_index=row,
                    original_target=int(self._streams[0][0][1][row].argmax()),
                    disputed=bool(self._disputed[row]),
                    **{k: int(v[row]) for k, v in self._fields.items()})

    def _changes(self, edit):
        if edit is None:
            return {}
        if not isinstance(edit, dict) or not isinstance(edit.get("kind"), str):
            raise ValueError("expected an edit with a kind")
        kind = edit["kind"]
        fields = {"noop": {"cursor"}, "single": {"batch", "slot"},
                  "event": {"site", "mark"}, "story": set()}
        if kind not in fields or set(edit) - {"kind"} != fields[kind]:
            raise ValueError(f"unknown edit or incorrect fields for {kind!r}")
        if kind == "noop":
            _index("cursor", edit["cursor"], self.steps + 1)
            return {}
        if self.branch == "base":
            raise ValueError("receipt edits require an experience branch")
        if kind == "single":
            i = _index("batch", edit["batch"], self.steps)
            return {i: [_index("slot", edit["slot"], self._indices[0].shape[1])]}

        if kind == "story":
            if self.branch == "even":
                raise ValueError("story requires A, B, A2 or B2")
            key = ("story",)
        else:
            site = _index("site", edit["site"], j.SITES)
            mark = _index("mark", edit["mark"], j.EVENTS)
            key = ("event", site, mark)
        if key not in self._cache:
            rows = self._disputed if kind == "story" else (
                (self._fields["site"] == site) & (self._fields["mark"] == mark)
            )
            positions = {}
            for i, slot in rows[self._indices[0]].nonzero().tolist():
                positions.setdefault(i, []).append(slot)
            self._cache[key] = positions
        return self._cache[key]

    def plan(self, edit=None):
        """Return a JSON-safe map of zero-based batch indices to receipt positions."""
        positions = self._changes(edit)
        scope = {
            None: "intact", "noop": "unchanged continuation",
            "single": "flip one binary receipt target",
            "event": "flip every view and presentation of one event",
            "story": "flip every A/B-disputed receipt across all views and presentations",
        }
        return dict(edit=None if edit is None else edit.copy(),
                    scope=scope[edit["kind"] if edit else None],
                    cursor=min(positions, default=(edit or {}).get("cursor", 0)),
                    count=sum(map(len, positions.values())),
                    changed={str(i): slots.copy() for i, slots in positions.items()})

    def batch(self, i, edit=None):
        _index("batch", i, self.steps)
        slots = self._changes(edit).get(i)
        x, y, n = (torch.cat([tab[k].index_select(0, ids[i])
                              for (tab, _), ids in zip(self._streams, self._indices, strict=True)])
                   for k in range(3))
        if slots:
            # Only the two legal buttons change. y is fresh storage from cat.
            y[slots, :2] = y[slots, :2].flip(1)
        return x, y, n

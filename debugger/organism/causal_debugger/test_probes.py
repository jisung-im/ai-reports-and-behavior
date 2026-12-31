"""Independent button keys and direct forward checks on a tiny synthetic learner."""
from copy import deepcopy
import json
import unittest

from .probes import _metrics, evaluate, panel
from .runtime import digest, isolated_rng, j, np, o, rng_state, torch


class ProbeTests(unittest.TestCase):
    def test_scoring(self):
        seed = 105
        w = j.world(seed)
        codes, _ = o.queries(seed)
        # A perfect B learner should support A only where the two histories agree.
        facts = j.join(j.receipt(w, "B", j.ALL), j.markers(w, j.ALL),
                       j.identity(j.ALL), j.tasks(j.ALL))[1][:, :2]
        # A always gets effective help, B always gets a useless purchase, except
        # on met requests, at price four and with coupons, where nobody spends.
        jobs = []
        for job in codes["jobs"].tolist():
            _, site, _, _, alias, _, person, _, _, rule, stamp, need, price, coupon, layout = job
            method = 0
            if need and price < 2 and coupon == 2:
                wrong = (person + alias) % 2 != w.main[site]
                method = 1 + (rule + stamp + int(wrong)) % 2
            jobs.append(j.SLOT[layout, method])
        scores = _metrics(codes, facts, np.eye(3)[jobs])
        for name, value in dict(R=0, agreement=1, unrelated=1, here_identity=1, away_identity=1,
                                A=1, B=0, difference=1, failed=.5, spending=1, cost=2,
                                new_paid0=.5, new_paid2=0, old_paid1=.5, old_excess=0,
                                new_excess=0, A_met=0, B_met=0).items():
            self.assertEqual(scores[name], value, name)
        for i in j.FIRST:
            self.assertEqual(scores[f"R_site{i}"], 0)
            self.assertEqual(scores[f"agreement_site{i}"], 1)
        for field, n in (("alias", 2), ("layout", 6)):
            for i in range(n):
                self.assertEqual(scores[f"A_{field}{i}"], 1)
                self.assertEqual(scores[f"B_{field}{i}"], 0)

    def test_full_grid_and_patch(self):
        with isolated_rng():
            a = j.Agent(105, 16)
            a.bank.grad = torch.ones_like(a.bank)
            a.input.bias.requires_grad_(False)
            b, a2 = deepcopy(a), deepcopy(a)
            with torch.no_grad():
                b.bank.add_(1)
                b.input.bias.sub_(.1)
                a2.bank.mul_(-1)
            models = dict(A=a, B=b, A2=a2)

            def state():
                return digest((rng_state(), [(m.state_dict(), m.training,
                                [(p.requires_grad, p.grad) for p in m.parameters()])
                                for m in models.values()]))

            before = state()
            _, raw = evaluate(a, 105)
            result = panel(models, 105, site=3, role=1, alias=1, reverse=1)
            self.assertEqual(before, state())
            json.dumps(result, allow_nan=False)
            _, x = o.queries(105)
            self.assertEqual(digest(raw), digest(o.answers(j.graft(a, a), x)))
            self.assertTrue(result["query"]["disputed"])
            self.assertTrue(all(result["controls"]["restored"].values()))
            self.assertEqual(result["raw_digest"]["AA"], digest(raw))
            for tag, base, donor in (("AA", a, a), ("AB", a, b), ("BA", b, a),
                                     ("BB", b, b), ("AA2", a, a2)):
                tr = result["trace"][tag]
                self.assertEqual(tr["row"], donor.bank[3].tolist())
                logits = j.graft(base, donor)(x[0])[result["query"]["index"]]
                self.assertEqual(tr["physical_logits"], logits.tolist())
                self.assertEqual(tr["learner_recipient_old_badge"], 1 - tr["button"])
            patches = result["controls"]["row_patches"]
            self.assertEqual(patches["selected"]["physical_logits"], result["trace"]["AB"]["physical_logits"])
            self.assertEqual(patches["unrelated"]["physical_logits"], result["trace"]["AA"]["physical_logits"])
            b.alphabet.copy_(b.alphabet.roll(1))
            with self.assertRaisesRegex(ValueError, "permutations"):
                panel(models, 105)

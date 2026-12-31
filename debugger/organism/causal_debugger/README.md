# Rewind a learned-swap learner

Use this debugger to ask what changes after a particular training example. It records both phases of the local [learned-swap trainer](../learned_swap/practice.py). You can replay an unchanged run, change one answer or a whole event, and inspect which training quantities and frozen responses change first.

[Verified example and limits](../../outputs/persistent-agent/causal-debugger/README.md) · [Small trace](../../outputs/persistent-agent/causal-debugger/trace.json) · [Short introduction](../../README.md)

## Try it

Run from the `debugger` folder. The short example needs the study source, Git, PyTorch and NumPy. It works offline without historical checkpoints or a GPU. Each invocation makes fresh local runs.

```sh
python -I -B organism/causal_debugger/cli.py demo
```

The demo uses development seed 101, width 24 and 32 updates in each phase. It checks the original trainer, a single changed receipt, an unchanged continuation, a rewrite to history B and frozen row controls. Use it to check the machinery. The tiny learner has had very little practice.

## Reproduce the released example

**Not possible from this release.** The archive preset needs the local study locks, results, receipts and original run files, which are not included. The commands are kept as a record. Names are immutable. The following commands use new names, so change the three names together if repeating. Each command starts a fresh interpreter. Add `--json` at the end of any command for machine-readable output.

```powershell
$py = 'python'
$dbg = 'organism/causal_debugger/cli.py'
& $py -I -B $dbg record replayA --preset archive --seed 979301 --rate equal --branch A --stride 64 --window experience:137:138
& $py -I -B $dbg rewind replayA 137 --slot 32
& $py -I -B $dbg fork replayA one --single 137 32 --window experience:137:138
& $py -I -B $dbg compare replayA one
& $py -I -B $dbg fork replayA event --event 0 4
& $py -I -B $dbg compare replayA event
& $py -I -B $dbg verify replayA one event
& $py -I -B $dbg frozen replayA --site 0 --mark 4 --role 1 --alias 1 --reverse 1
```

To inspect the verified local runs without recording anything, use the following commands while the ignored files are present.

```powershell
& $py -I -B $dbg compare released-979301 released-one
& $py -I -B $dbg compare released-979301 released-event --json
& $py -I -B $dbg rewind released-979301 1536 --phase common
& $py -I -B $dbg verify released-979301 released-one released-event
```

## Choose a clock and an intervention

A cursor counts **completed updates within one phase**. Experience step 0 inherits the common weights with an empty AdamW state. At step 137 the debugger restores checkpoint 128, replays batches 128 through 136, and is ready to train on batch 137. That batch's pre-update logits correspond to 137 complete updates. Its new weights and monitor responses appear at 138. Use `--phase common` to rewind practice. Forks edit only experience. Make each fork from the intact recording.

| Operation | Meaning |
|---|---|
| `rewind replayA 137 --slot 32` | Decode the next example. The seed, phase, branch, rate, batch, stream and slot identify a presentation. A table row can recur. |
| `fork replayA one --single 137 32` | Flip the two legal target buttons once. Slots 0–159 are receipts. All future targets keep their original values. |
| `fork replayA event --event 0 4` | Invert site 0, event 4 every time it appears, including both workers, both aliases and both answer orders. Site and event numbers start at zero. |
| `fork replayA other --story` | Flip every A/B dispute, retaining the same order. A becomes B, A2 becomes B2, and vice versa. Unavailable for the even history. Verification also runs the matching untouched trainer. |
| `fork replayA same --noop 137` | Resume with all targets unchanged. Every recorded field must match. |
| `frozen replayA --json` | Read A and B with their own and each other's banks, plus A with A2's bank. Trace the first disputed receipt at site 0 by default. |

Training forks keep optimizer moments, parameter order, inputs, masks, batch order and both learning rates. Only targets change. The frozen intervention copies **weights only** with learning disabled. There is no optimizer transplant or continued training of a graft. The frozen panel always uses matched A, B and A2 siblings at the recording's rate, even when a different branch was recorded.

## Read a comparison

- The first table compares IDs, inputs including valid button counts, targets, logits before the update, loss, clipped gradients, optimizer state, parameters and buffers, and probe probabilities after the update. `never` is JSON `null`. No tolerance is used for tensor comparisons.
- The **monitor** reads all 64 focal receipts with worker, alias and order zero. It also probes each focal person on a live price-two job with service 0, field 1, rule and stamp zero, alias and layout zero and no coupon. The two probes run on separate copies after each update. `monitor_delta` gives child minus parent indexed by completed update minus one. `reversals` lists completed updates where the nonzero sign changes, skipping exact ties. Very small differences can change sign through rounding.
- The **balanced endpoint** uses all original queries in their original batches. R is probability on history A's answer for the four disputed events per focal site, including when scoring B. Agreement is accuracy in probability on the four shared events. Event support uses all eight views of one receipt. A and B are effective purchase probabilities for each person, averaged over the new live two-credit offers, both aliases and all six layouts. Difference is A minus B. Spending includes failed purchases. Cost is expected credits debited. For a focal event, site_A and site_B restrict helping to that site.
- JSON also includes per-site facts, identity, unrelated sites, each price, met needs, failures and layout and alias splits. Frozen traces show the selected row, query vectors, product, sum, hidden state, raw logits, physical button permutation, decoded recipient and rescue checks. The selected row patch must reproduce AB on this query. The unrelated row must reproduce AA.
- A first difference gives an order in time. It does not prove mediation. The original study did not establish a person-specific helping preference. A replay cannot identify how such a preference transfers.

## Python API

Use a fresh interpreter with assertions enabled. Import the package from `organism` before importing PyTorch. The locked trainer sets CPU thread counts at import. The CLI arranges the same import path under `-I -B`.

```python
import sys
sys.path.insert(0, "organism")
from causal_debugger.tape import Run, record, fork
from causal_debugger.checks import compare, verify, frozen
from causal_debugger.probes import evaluate

run = record("devA", seed=101, stride=8)
state = run.rewind(9)                 # independent, trainable copy with clean gradients
schedule, rows, metadata = run.phase("experience")
print(schedule.describe(9, 0), rows[8]["loss"])
scores, (facts, jobs) = evaluate(state.net, 101)
child = fork(run.name, "devB", {"kind": "story"})
print(verify(child.name)["phases"]["experience"]["matched_trainer"])
print(compare(run.name, child.name)["first"])
print(frozen(run.name)["query"])
print(Run("devA").rewind(0, "common").cursor)
```

## Storage and verification

Run names live under [the ignored run directory](../../outputs/persistent-agent/causal-debugger-runs/). Before writing, the debugger checks Git ignore coverage and creates a new directory exclusively. A child stores a hash link and its own suffix. Keep the parent. Only a completed run with a matching manifest checksum can be opened. These hashes detect accidental changes. Use trusted local files.

Snapshots include named weights, both permutation buffers, modes, gradient flags, optimizer groups and moments, cursor and CPU random states. The manifest pins versions, deterministic settings, source hashes, phase lengths, data hashes and both full index streams' generator states and schedule hash. Four index arrays are rebuilt at the original phase length. Only then is the cursor applied. Default strides are 8 for the CLI fixture and 64 for the archive. The two JSONL logs contain scalar summaries and digests, including a small fixed set of monitor probabilities. Tensor dumps are optional. `--window experience:137:138` saves only batch 137, with its IDs, inputs, targets, logits, loss, clipped gradients and resulting optimizer and model. Load with `torch.load(path, map_location="cpu", weights_only=True)`.

`record` times the unmodified trainer and recorder separately, then checks weights and raw predictions. `verify` replays through every checkpoint and compares the intact trajectory with another execution of the original training function using temporary observers. Observers run in the isolated process and are removed on exit. Verifying a fork also replays the original continuation and checks exact recovery. Historical intermediate steps are **reconstructed**. Only the archived common and final states and their probabilities can be checked against the past. A mismatched source, version, lock or checkpoint stops the operation. Record a new fixture if the archive is unavailable.

Run all offline tests, including a fresh-process replay and deliberate corruption cases, with

```sh
python -I -B -m unittest discover -v -s organism/causal_debugger -t organism
```

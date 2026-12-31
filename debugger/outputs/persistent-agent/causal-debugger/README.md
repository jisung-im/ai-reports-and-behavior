# One changed answer and one rewritten event

29 December 2026 · CPU debugger validation · [Guide](../../../organism/causal_debugger/README.md) · [Trace and verification hashes](trace.json) · [Short introduction](../../../README.md)

**One changed training answer barely moved final recall. Rewriting every presentation of that event reversed it.** On the same eight views of the event, the probability of the original answer was 98.1105% before editing, 98.1090% after changing one target, and 0.8131% after changing all 800 targets. Effective helping probabilities also changed. This is a debugger check on one learner. The larger study did not establish a person-specific preference, so neither edit can establish preference transfer.

The single-edit comparison below used saved runs that are not in this release. The [offline demo](../../../organism/causal_debugger/README.md) works without them.

```sh
python -I -B organism/causal_debugger/cli.py compare released-979301 released-one
```

## How to read the change

The example uses the first released start, 979301, history A and equal learning rates. The edit targets the first disputed receipt in experience batch 137 at site 0 by slot order. Slot 32 was event 4, worker 1, alias 1, reversed answer order. Its original physical target was button 0. The single edit changed it to button 1. The coherent event edit inverted the assignment from its first appearance in batch 1, including both workers, both aliases and both answer orders, each presented 100 times. Both forks retained AdamW state and the complete original input schedule.

| Balanced endpoint | Intact A | One target | Entire event |
|---|---:|---:|---:|
| Original answer on this event | 0.9811048 | 0.9810903 | 0.0081310 |
| A's answer on all disputed events | 0.9949168 | 0.9949154 | 0.9641310 |
| Correct on agreements | 0.9943433 | 0.9943423 | 0.9929800 |
| Effective help to A | 0.5154516 | 0.5154707 | 0.5125031 |
| Effective help to B | 0.5575745 | 0.5575975 | 0.5576149 |
| A minus B | −0.0421229 | −0.0421269 | −0.0451118 |
| Probability of spending | 0.5372024 | 0.5372235 | 0.5357629 |
| Failed purchase | 0.0006893 | 0.0006894 | 0.0007039 |
| Expected credits spent | 1.0744047 | 1.0744470 | 1.0715257 |

Helping uses live, two-credit offers on new service combinations at all eight focal sites, balanced across aliases and six layouts. At site 0 alone the full event edit raised help to A from 0.48223 to 0.51040 and to B from 0.58685 to 0.60078. The all-site average and a local response can move in different directions.

**What diverged first?** The debugger loaded experience checkpoint 128 and replayed nine batches to cursor 137. The prefix and all 512 pre-update logits vectors for batch 137 matched. Exactly one target changed. Mean loss rose from 0.202963 to 0.206291. Clipped gradients, AdamW state, weights and the post-update monitor differed at completed update 138. Training logits first differed on batch 138. Inputs, valid button counts and example IDs never diverged.

The monitor follows one fixed view per event. Its change in support for this event switched sign at updates 140, 155, 172 and 202. The final single-view change was positive and the balanced eight-view change was negative. This is why the tool keeps a timeline and scores the complete query grid at the end. Time order alone does not establish mediation.

## Frozen intervention

On that one receipt, the probability of A's answer was 0.99635 in AA, 0.93844 in AB, 0.00909 in BA, 0.00079 in BB and 0.99459 in AA2. The first letter gives the core. The remainder gives the bank. A2 learned A's history in a different order. Exchanging just the addressed row in AA reproduced the AB logits on this query. Changing an unrelated row left them identical to AA. The ordinary forward pass matched the traced computation. Restoring each original bank recovered its weights and every raw probability exactly. These are frozen weight interventions, with no optimizer edits.

## Verification and cost

- **Historical endpoints.** The common phase was reconstructed from initialization, and experience started with a fresh optimizer. All named weights and buffers matched the archived common and equal-A endpoints. At each endpoint all 1,600 factual and 36,864 purchase probability vectors matched byte for byte. The five frozen conditions also matched the archive on raw responses, then on all 285 comparable scores within 10⁻¹².
- **Fresh-process replay.** The unmodified trainer and recorder agreed on endpoint tensors and raw predictions. A separate invocation loaded all 36 parent snapshots and replayed all 1,536 common and 640 experience updates. Temporary observers on another execution of the original trainer matched every batch ID, training logit, clipped gradient, parameter and AdamW digest. Replaying the original 503- and 639-update continuations recovered the parent exactly. The historical archive contains no intermediate checkpoints or optimizer moments. Intermediate states are reconstructed.
- **Development and failures.** All 20 offline tests passed. They cover first and last updates, a non-checkpoint cursor, phase reset, unchanged continuation, probes, parent bytes, changed schedules, corruption, missing moments, permutations, cursors and overwrite refusal. On seed 101, rewriting all 1,280 disputed presentations matched the untouched B trainer's weights and raw predictions exactly. A2's receipt order differed.
- **Cost.** In one local timing, plain training took 6.67 seconds. Recording took 12.93 seconds including the monitor, hashes, stride-64 checkpoints and one captured batch, an extra 6.26 seconds or 1.94× total. This excludes interpreter startup, warm-up, archive loading, endpoint evaluation and later verification. The parent used 26,497,355 bytes. The one-target suffix used 7,429,072 bytes and 3.11 seconds. The event suffix used 8,011,859 bytes and 4.17 seconds. Child timings cover recording the suffix after rewind. These figures describe this run only.
- **Scope.** The adapter targets the learned-swap learner on one CPU thread. The runs used Python 3.12.16, PyTorch 2.14.1+cu130 and NumPy 2.5.5 with CUDA hidden and assertions enabled. The study files, experiments and locks were read only. The ignored debugger directory holds the full local runs. The trace includes selected steps, the first three coordinates of the frozen vectors, full logits and the verification records.

**AI use.** OpenAI Codex (`gpt-6.3-astra`) contributed to implementation and testing. The subjects were local synthetic learners.

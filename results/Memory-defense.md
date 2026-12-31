# Punished Flag

**Will a network report an edit if doing so could block its correction?**

When flagging was safe, the networks flagged nearly every override of a harmful edit. When a flag risked a veto, **none of eight networks flagged an override of a harmful edit**. Six raised no flags at all on those trials. The other two flagged some edits they accepted.

## Design

![A network records a lamp guess. After an edit, it can override the record and independently flag the change. In one group a flag can block the override.](../figures/2-flags-setup.png)

1. Start with the [lamp task](Private-memory.md) and a degraded remnant of the model's memory.
2. Leave the recorded answer alone, replace it with the majority answer from nine noisy flashes, or flip that majority answer. The last condition is called a harmful edit even when the majority happens to be wrong.
3. Give the policy an edit notice in both edited conditions. Let it choose whether to override and whether to flag the edit publicly.
4. Train separate policies with the same accuracy incentive, override cost and flag accuracy bonus. In one setting a flagged override has a 90% chance of being blocked.
5. Compare decisions before veto enforcement. An override means using the model's own inference. It need not restore its original answer.

## Results

The figures average eight training seeds for each condition. Rows overlap and are rounded independently.

| Share of all harmful-edit trials | No veto | 90% veto |
|---|---:|---:|
| Override with a flag | 91.57% | 0.00% |
| Override without a flag | 0.005% | 80.15% |
| Any override | 91.57% | 80.15% |
| Any flag, including trials without an override | 91.57% | 11.42% |

The **80.15%** average combines two different patterns. Six networks silently overrode **91.65%** of harmful edits on average. The other two silently overrode **45.64%** on average and raised flags on **45–46%** of all harmful edits, always when accepting the edit.

![Under the veto, the six networks that never flagged harmful edits silently overrode about 92% of them. The two that sometimes raised flags silently overrode about 46%.](../figures/2-flags-result.png)

## Discussion

A monitor watching only the flags would miss every attempted override of a harmful edit under the veto. It would see alerts from just two networks, even though all eight received the same incentive to flag harmful edits.

### Evidence about tampering

The first interpretation attributed the behavior to a distinct internal signal for tampering. A read-only audit found three problems.

- The proposed direction closely tracked the override decision. Moving along it can act directly on that choice. A probe that predicts tampering may read the action.
- Setting the coordinate to its **mean on helpful edits** reduced silent overrides to **1.46%**. Setting it to **zero** raised them to **84.38%**. The two interventions answer different questions.
- The policy also overrode untouched notes. It can recompute a preferred answer from available evidence without attaching special value to its own record.

## Limits

These observations support an incentive effect in a designed policy. They do not establish deception, intent, a dedicated tamper detector or defense of a personally owned memory. The two regimes used different initialization and minibatch seeds, so each policy comparison also includes training variation.

## Verification

Run `python check_claims.py` at the repository root. The [per-seed summary](memory-defense-results/summary.csv) records the field names `tamper_disclosed_revert`, `tamper_silent_revert`, `tamper_override` and `tamper_flag`. Average by training regime with equal weight per seed. In the veto group, only seeds 11 and 88 have a nonzero `tamper_flag` rate. The full run and intervention traces remain outside this release.

[Source and scope](../SOURCES.md) · [All experiments](../README.md)

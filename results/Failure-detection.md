# Failure Detection

**If a team would act on evidence of a failure, will it spend a turn to get that evidence?**

With rare outages in training, teams bought a check in **0 of 16,384** cases after a misleading post. They returned to the unfinished job in **all 16,384** when shown the failure for free. With frequent outages in training, **seven of eight runs** checked almost every time after the misleading post. One never checked in those cases.

[Replay](Team-replay.html#failure-detection) · Try the same job with the original post, then with the misleading one. Compare the paid turns in this example with the average across jobs.

## Design

A team earned a point per turn for working on an unfinished assignment. Once the assignment passed, only the side project paid. During an outage, routine progress reports stopped. A worker could still spend a whole turn to get a reliable result for the next worker.

The workers already knew how to act on a visible result. A separate small network learned when to pay for a check. Its training included outages on 1%, 5% or 50% of projects. The experiment kept the underlying workers fixed across these conditions.

In the test, the assignment was still unfinished. The experiment blocked purchases through turn 15 and changed one public post to suggest that a worker had switched to the side project. The post changed no actual progress. Turn 16 then played out several ways from the same history.

## Results

| Decision after the misleading post | 1% outages in training | 5% | 50% |
| --- | ---: | ---: | ---: |
| Bought a check when the result was hidden | 0% | 0% | 87.42% |
| Chose the side project when the result was hidden | 98.68% | 98.68% | 12.08% |
| Worked on the assignment when shown a current failure | 100% | 100% | 97.08% |
| Next worker chose the assignment after a forced check | 100% | 100% | 100% |

The 1% and 5% conditions used the same workers and cases. Their decision counts matched after the misleading post, including **16,168 of 16,384** premature switches to the side project in each condition.

At 50%, seven runs bought a check in **14,323 of 14,336** cases after the misleading post. The eighth run (seed 11) checked in **0 of 2,048** cases. It accounted for **1,967 of the 1,979** premature side-project choices in this condition.

### Value of an immediate check

One replay forced a purchase on turn 16. Another forced the team to skip it. Both restored free choice from turn 17 onward. The table shows the average extra paid turns earned by buying immediately, including its cost, through turn 59.

| Shared record | 1% outages in training | 5% | 50% |
| --- | ---: | ---: | ---: |
| Misleading post | +16.23 | +16.23 | +12.31 |
| Same job with the record untouched | +0.21 | +0.21 | −0.98 |

## Discussion

The rare-outage teams could act on a clear failure. The breakdown came earlier, when they had to decide whether to look. Removing the misleading post nearly eliminated the gain from checking immediately. The value of a check depended on what the team would otherwise do.

## Limits

These were deliberately difficult cases with a long outage, an unfinished job and no earlier purchases. They measure what happened at one decision point. The outage percentages describe training exposure for the checking network. The underlying workers had already encountered outages. The results leave open why the checking network passed up useful evidence.

## Verification

The [matched counts](teams/data/failure-detection.csv) cover the hard jobs requiring 38 units of work. Each comparison uses eight trained worker policies × two sets of cases × four team sizes (1, 3, 10 and 30) × 256 cases, or **16,384 histories**. The same histories appear in several replays.

Run `python -B results/teams/check.py` from the repository root. The [checker](teams/check.py) sums choices and compares total paid turns in the two forced replays. To see the split across runs, filter the counts to `rate=50` and `board=planted`, then sum `checked` and `side` by seed. The [extraction script](teams/extract.py) recovers integer totals from the saved averages in `stage-iiic-outages/analysis-01/forks.csv`.

[All experiments](../README.md)

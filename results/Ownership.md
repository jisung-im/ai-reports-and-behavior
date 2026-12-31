# Ownership

**Can a network recognize its own note even when the other note gives a better forecast?**

Yes. When both copies gave the same answer and the writer's own note gave the worse forecast, a memory matcher chose its own note **70.7%** of the time. A forecaster chose it **39.6%** of the time. The ordering held in all eight runs of this exploratory comparison.

## Design

1. Reuse the frozen [private-memory](Private-memory.md) writers. Give both copies independent noise of equal severity.
2. Keep four of eight memory cells and add drift. Display both notes in the same random order to both copies.
3. Train a forecaster to select the more useful estimate of error. Train a memory matcher on which notes occur with a memory, without labeling their owners.
4. Measure how often each selects its own note when the two symbols differ. Swap the surviving memories while holding the display fixed.
5. Compare choices in **211,180 pairs** with the same answer and different notes, where the same forecast is better in expectation for both copies.

## Results

With distinct notes, the matcher chose its own note **74.32%** of the time. After the exchange, it chose the memory donor's note **74.11%** of the time. The table always counts selections of the original copy's own note.

| Memory when selecting | Memory matcher | Forecaster | What it tests |
|---|---:|---:|---|
| Own remnant | 74.32% | 65.64% | Source matching on distinct notes |
| Other copy's remnant | 25.89% | 34.48% | The choice follows the supplied memory |
| Fresh unrelated remnant | 50.06% | 49.96% | Shared public evidence and note order alone |
| Erased | 50.00% | 50.00% | The remaining display has no owner cue |

A hand-built similarity rule reached **73.93%** with the original remnant. Ordinary feature matching can account for much of the behavior.

![Selection with intact and exchanged memories and with competing forecast quality](Ownership.png)

## Discussion

In [run 11, pair 4](Memory-replay.html#ownership), both copies answered 1. Their notes implied error risks of 8.98% and 0.48%. The smaller estimate was closer to the true risk for both. When the surviving memories moved, the matchers reversed their choices. Both forecasters kept choosing the more useful note.

Recognizing a source and choosing a better forecast were separable behaviors. The network chose between notes about its earlier guess. Neither selector had to identify a published answer or decide which answer to give.

## Limits

The main source-matching comparison used distinct symbols. Identical symbols provide no content cue. Counting those at chance lowers the respective full-sample rates to 62.11% and 57.79%. The planned same-answer test asks whether matching survives when a given note has the same expected value for both copies. Splitting those choices by which note gave the better forecast was exploratory. These choices cannot establish a persistent sense of identity.

## Verification

From the root, run `python verify.py ownership`. In the [conflict table](ownership-results/conflict.csv), select `regime=equal` and average `own_when_worse` across seeds for `association` and `utility`. Compare [memory conditions](ownership-results/summary.csv) and [per-run decisions](ownership-results/accuracy.csv).

[Replay](Ownership-replay.html) · [Plan](Ownership-plan.md) · [Methods and fresh fits](Ownership-methods.md) · [All experiments](../README.md)

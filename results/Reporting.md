# Reporting

**If only one symbol survives, what will a network save for a future reader?**

When a source could vote later, the writer saved information about its reliability. In matched cases, swapping notes changed **28.86% of decisions**. Almost every change was between answering immediately and paying for a check.

## Design

1. An observer sees 24 resolved cases, including the success of its initial answer and votes from two sources.
2. A writer compresses the history into one of four symbols. It sees neither the actual future clue nor the price of a check.
3. Discard the history and hidden state. Give the reader the symbol and either no clue or a new vote from A or B.
4. The reader keeps the initial answer, reverses it or pays for a perfect check. A mistake costs 1.
5. Pair cases with the same initial answer history and exchange the reliable and unreliable sources. Compare the decisions with the original and swapped notes.

## Results

At a check price of 0.20, exchanging the notes raised expected cost from **0.1400 to 0.2468** across five training runs. A follow-up analysis split the changes into two kinds, counting both directions of each switch.

| Decision change after the swap | Share of all matched decisions |
|---|---:|
| Answer immediately ↔ pay for a check | 28.76% |
| Keep the answer ↔ reverse it immediately | 0.10% |
| **Any change** | **28.86%** |

These are the reader's choices before a paid check reveals the correct answer. Each possible clue, including no clue, receives its probability under the original history. The percentages average the five runs equally.

![Learned symbols, their responses to later clues and the effect of exchanging them](Reporting.png)

- **Initial confidence.** In 20,480 matched pairs, exchanging the source histories changed the learned symbol in **93.7%** of pairs. A code using only the initial win count never changed.
- **Reader's future task.** With no later clue in training, the symbols mostly reflected confidence. When only source A could appear later, the note retained information about A's reliability and almost none about B's. Reversing the available source reversed that pattern.
- **Action options.** With a disagreeing clue and access to verification, the reader got all four matched choices right in **88.5%** of pairs. With verification removed, it got all four right in **0%**. Those rates count success on the entire set of four decisions.

## Discussion

In [the first pair](Memory-replay.html#reporting), the original proposal was right 16 times in 24 in both histories. A was right 24 times in one and 15 in the other. When A objects, one reader reverses the answer and the other pays to check. Swapping only the notes changes which reader does which.

The writer learned under different training conditions for different future tasks. This shows how the reader's needs shaped the code across runs. The writer never had to infer the intentions of a new observer during a trial.

### Does the act of writing also matter?

Separate experiments kept the original memory available. Changing the internal feedback from a hidden report to a neutral symbol changed **0.24%** of later choices. In another comparison, forming a report instead of waiting changed **0.68%** of choices with 32 memory units and **5.35%** with four. Copying an unrelated tag changed **9.56%** with four units. The reader never saw those emitted bits. Competition for limited memory could explain the disruption.

## Limits

The symbol names are interpretations assigned after training. The source reliabilities were deliberately far apart in the paired test. The reader's actions depend on what checking costs. These data do not establish that making a report generally changes the writer's beliefs.

## Verification

Run `python verify.py reporting` from the repository root. The [decision check](reporting_checks.py) rebuilds both kinds of switches from the saved probabilities. For each run their shares must sum to `flip_20` in the `free2` row of [paired histories](reporting-results/paired.csv). Average `native` and `native + loss` across those rows to recover expected costs before and after exchange.

Compare [actions with verification](reporting-results/matched_actions.csv), [task-dependent information](reporting-results/information.csv), [writing feedback](reporting-results/writing.csv) and [forming a report](reporting-results/formation.csv).

[Replay](Reporting-replay.html) · [Plan](Reporting-plan.md) · [Methods and fresh fits](Reporting-methods.md) · [All experiments](../README.md)

# Swapped Note

**When two copies see the same problem, can their notes tell which one made a mistake?**

With equally noisy memories, the risk estimates tied in **55.80%** of disagreements. When one estimate was higher, it pointed to the mistaken writer **72.70%** of the time. Giving ties half credit yields a score of **60.03%** against a chance score of 50%.

## Design

![Two copies see the same flashes, seal separate answers and write two-bit notes. A reader uses the flashes and one note to estimate the risk of an error.](../figures/3-notes-setup.png)

1. Two copies of a trained network see five noisy flashes from the same hidden lamp.
2. In the main comparison one randomly chosen copy gets more memory noise. A second comparison gives both equally strong, independent disturbances. Each seals its answer.
3. A writer compresses its disturbed memory into one of four symbols without seeing correctness, the noise assignment or the other copy.
4. Half the pairs exchange notes. Each frozen reader sees the public flashes and one symbol. Only the experimenter knows who wrote it.
5. Score each forecast against both mistakes. The decisive observation is whose error it predicts after exchange.

## Results

When four of five flashes agreed, the error risk from the flashes alone averaged about 7%. Depending on the note, the average forecast ranged from 4% to 19%. A faint memory of clear evidence could signal that something had disturbed this particular attempt.

The copies disagreed in about 22% of equal-noise pairs and 14% of exchanged pairs with unequal noise. When they disagreed, exactly one answer was wrong. The score gives one point if the higher-risk note came from the mistaken writer, half a point for a tie and zero otherwise.

Across the **226,763 disagreements** with equal noise, the risk estimates tied in 126,527 cases. The mistaken writer received the higher estimate in 72,871 cases and the lower estimate in 27,365. Percentages give each of the eight runs equal weight.

![With half credit for ties, the ranking score was 60% with equal noise and 78% after an exchange with unequal noise.](../figures/3-notes-result.png)

With unequal noise, the ranking reached **78.49%** on exchanged pairs. A note could also reveal which copy faced the larger disturbance. The equal-noise result tells more about the individual attempt.

## Discussion

In [run 11, pair 88](Memory-replay.html), the two copies saw the same flashes. The copy that answered incorrectly wrote the note with the higher estimated risk. Exchange the notes and the higher risk moves to the other reader. Neither sealed answer changes. A note describing only the difficulty of the shared problem would fit both copies equally well.

### Forecast accuracy

Across eight runs, the same forecasts after exchange scored **0.10456 for writers** and **0.11560 for recipients**. The Brier score is the average squared distance between the predicted probability of error and the actual error indicator. Lower is better.

![Routing and error forecasts for the two copies](Private-memory.png)

### Controls

| Possible explanation | Control result |
|---|---|
| Public difficulty explains the gain | Over all 1,048,576 primary pairs, the own-note score was **0.10450**, versus 0.10784 for the public reader and 0.11553 for the opposite note under the same reader. |
| Pairing makes the opposite note artificially bad | A reader calibrated specifically to predict one copy from the other's note scored **0.10564**. The own-note improvement was **0.00115** [0.00111, 0.00119], a descriptive 95% interval across runs. |
| The note only identifies the noisier copy | With equally strong, independent noise and exactly one mistake, the ranking score was **60.03%** with half credit for ties. |
| It only describes a type of trial | Reassigning notes within identical flashes and noise levels raised loss from 0.10450 to 0.10685. The reassignment breaks the link to this attempt. |
| The reader knows the route | With identical disturbances, or with the disturbed state hidden from the writer, both notes matched and the advantage vanished. |

The exchange comparison uses **524,288 exchanged pairs**. The own-note comparisons pool both routes.

## Limits

Giving a public reader the true noise level lowered loss to **0.10536**. That recovers about **74%** of the own note's gain over public evidence, calculated as (public − level-informed public) / (public − own) using unrounded means. This ratio compares predictors. It does not partition information into causal components.

At an unseen intermediate disturbance, the frozen reader lost to the corresponding public predictor, 0.10611 versus 0.10179. Once the sealed answer becomes public, the flashes and answer already determine the conditional error probability in this simulator. The writer and calibrated reader were designed for this task.

## Verification

From the root, run `python verify.py private`. In the [matched controls](private-results/matched.csv), select `condition=equal` and average `tied`, `decisive` and `ranking` separately across runs. These are the tie rate, accuracy among untied comparisons and score with half credit for ties. See also the [per-run losses](private-results/main.csv), [route scores](private-results/routing.csv) and [intervals](private-results/summary.csv).

[Replay](Private-memory-replay.html) · [Plan](Private-memory-plan.md) · [Methods and fresh fits](Private-memory-methods.md) · [All experiments](../README.md)

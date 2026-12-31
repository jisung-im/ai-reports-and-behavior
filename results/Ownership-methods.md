# Report ownership · Methods and checks

[Main findings](Ownership.md) · [Original analysis plan](Ownership-plan.md) · [Trial replay](Ownership-replay.html) · [Summary data](ownership-results/summary.csv)

## Sequence of events

1. A fair hidden lamp generated five binary flashes, each independently correct with probability 0.75. For each of eight seeds, a frozen 16-unit GRU projected the sequence into eight cells. The encoder was trained to predict the lamp in the earlier private memory study. Reversing all colors reverses the clean trace.
2. Two identical copies saw the same sequence. Independent zero-mean Gaussian disturbances made their private traces differ. Both had standard deviation 1.55 in the main test. Each sealed the sign of its eight-cell mean as its answer.
3. Each wrote the index of its nearest learned prototype. The writer had previously fitted four centers by clustering disturbed traces with no error or source labels. It sorts the eight entries and minimizes squared distance over both global signs. The code is invariant to a permutation of the entries or a reversal of every sign. Symbol numbers vary by seed.
4. Each copy retained four randomly selected trace entries with fresh independent Gaussian drift of standard deviation 0.35. Other entries became zero. The report did not feed back into the state. The two notes appeared in the same random order to both recipients. Each network received the shared flashes and its own remnant. Candidate values selected two scores from its four possible outputs. The forecasting network also received the four counts of candidate symbols.
5. The selector picked the higher-scoring candidate. Each run repeated every evaluation with the order reversed and verified exactly reversed score differences. Order symmetry follows from the shared scoring architecture. Both choices were scored separately against the original writers. Ties earned half credit.

## What was trained

For each seed, 524,288 training pairs were sampled, half in expectation with both copies highly impaired and half with random assignment of standard deviations 0.28 and 1.55. Exchangeability allowed training on one focal copy, always indexed before shuffling. Its index never entered a network. Each update resampled lost cells and drift. The retained count came uniformly from `[1, 2, 4, 4, 4, 6, 8]`. Each selector used its own feedforward network with hidden widths 64, 64, 48, SiLU activations and four outputs. AdamW ran for 3,000 batches of 1,024, starting at 0.0035 and reducing to 0.0007 after update 2,301. No selector weights were shared between learning objectives. Both copies used the same weights within each objective.

**Forecasting (`utility`).** A frozen reader from the earlier experiment estimates the probability that an answer was wrong from the public flashes and a single note. Only its original low and high noise calibration data enter this test. Given the observed binary mistake indicator, compute the squared error of each forecast. Fit the left-minus-right score difference to the right-minus-left squared loss divided by `0.025 + |forecast difference|`. The divisor is positive and reweights training cases. The reader and outcomes supply training feedback. At selection neither forecast, answer nor outcome is an input.

**Co-occurrence (`association`).** The loss favors both symbols actually present in the episode equally, including repeated symbols. It disfavors two reports generated from independent traces with the same public flashes and noise combination. The network estimates an association for every symbol using binary logistic loss. Neither answer correctness nor authorship is a target. This is an explicit design for learning statistical associations. One positive note shares the focal memory's origin, while the other generally does not. The learned preference can exploit that asymmetry.

**Similarity (`similarity`).** The comparison computes the absolute mean and population standard deviation across nonzero cells. It picks the closest candidate prototype in this two-dimensional space by squared Euclidean distance. It has privileged codebook knowledge. It shows that a simple strategy suffices, without establishing that the trained networks implemented that strategy.

## Tests and estimands

Each seed used 65,536 fresh paired episodes per regime, with the same public draws reused across regimes. Exact public sequences recur because only 32 sequences exist. Generalization here concerns fresh private draws and held-out noise conditions. No fitting occurred on the test episodes. Each intervention used the same two notes, answer pair and random order. The memory exchange used the opposite underlying private trace with the recipient's own loss mask and later drift. Fresh replacement generated an independent trace matched on flashes and individual noise level.

Proportions average the two copies within each pair, then the eligible pairs within each run, then the eight run estimates equally. The descriptive 95% intervals use the sample standard deviation of the eight estimates multiplied by 2.3646 / √8. Interventions on the same episodes are paired. All-pairs scores count identical notes at chance. The main [scoring file](ownership-results/accuracy.csv) provides the counts by run. Summary counts in [summary.csv](ownership-results/summary.csv) are means per run.

**Forecast conflict, exploratory subdivision.** Given k positive flashes, the probability of lamp 1 is `1 / (1 + 3^(5 − 2k))`. Conditional on the flashes, the disturbance and answers carry no extra lamp information. For a sealed answer of 0 the error probability is this posterior, and for 1 it is the complement. A forecast closer to that probability has lower expected Brier loss. Both copies with a common answer therefore favor the same forecast. This comparison uses a quantity computed by the evaluator. It does not give the agent the answer. [Conflicts](ownership-results/conflict.csv) · [Observed and expected forecast losses](ownership-results/forecast.csv)

## How much memory was needed?

Own-note choice among different notes, with both copies equally impaired. The four-cell condition was primary. All counts except the last row include drift.

| Surviving cells | Forecasting | Co-occurrence | Similarity |
|---|---:|---:|---:|
| 0 | 50.0% | 50.0% | 50.0% |
| 1 | 58.9% | 54.7% | 54.0% |
| 2 | 62.4% | 64.0% | 62.6% |
| 4 | 65.6% | 74.3% | 73.9% |
| 6 | 65.1% | 81.3% | 81.7% |
| 8 | 62.0% | 84.1% | 90.5% |
| Exact original trace | 61.5% | 85.9% | 98.1% |

More surviving memory steadily improved co-occurrence matching. The forecast-trained agent's own-note rate peaked near four cells. A drop in matching is not itself evidence of worse forecasting. An observer with the exact trace and the full writer algorithm could recompute the note perfectly on distinct pairs.

| Noise at writing, four cells survive | Pairs with different notes | Forecasting | Co-occurrence | Similarity |
|---|---:|---:|---:|---:|
| Both high, 1.55 | 49.8% | 65.6% | 74.3% | 73.9% |
| Unequal, 0.28 and 1.55 | 95.1% | 70.0% | 78.4% | 90.9% |
| Both intermediate, 1.05 | 66.7% | 58.5% | 71.0% | 73.5% |

The last three columns again restrict to distinct notes. The intermediate level was omitted from fitting selectors and writers and from the reader table used here. Unequal impairment makes a severity-based shortcut available.

## Exploratory checks after the main results

On normal inputs, the co-occurrence agent agreed with the similarity rule on **85.6%** of distinct-note choices. Similar accuracy masked meaningful differences. Each test below repeated the original primary pairs with the same reports and no training.

| Input change | Forecasting | Co-occurrence | Similarity |
|---|---:|---:|---:|
| None | 65.6% | 74.3% | 73.9% |
| Rotate the eight cell positions by three | 65.7% | 74.3% | 73.9% |
| Reflect surviving values about their mean | 65.6% | 74.3% | 73.9% |
| Reverse all surviving signs | 44.2% | 56.5% | 73.9% |
| Reverse signs and complement the public flashes | 65.7% | 74.3% | 73.9% |

The sign change alone preserves both descriptive statistics and the writer's code. It changed 40.3% of the co-occurrence choices. Restoring agreement between the signs and the public display recovered the original aggregate performance. This suggests use of the relationship between evidence and memory. Sign reversal on its own creates atypical inputs, so it cannot establish a unique internal algorithm. Reflection about the mean modifies only the remnant and need not preserve the full writer's code.

In each run two writer prototypes had standard deviation above 0.8. **186,968** of the 261,013 distinct pairs used those same two broad-spread symbols. With only this single pair of symbol values per run, co-occurrence still reached **72.5%**, forecasting 67.8% and similarity 72.2%. Discriminating between high and low spread alone cannot explain this subset. [Features](ownership-results/features.csv) · [Spread grouping](ownership-results/spread.csv) · [Symbol combinations](ownership-results/combinations.csv)

## Reproduction

From the repository root, check the cached experiment with NumPy. The checker works on temporary copies. It leaves the archived tables unchanged.

```sh
python verify.py ownership
```

For a fresh fit, install the [training dependencies](../requirements-train.txt), then run these commands in order from the repository root. Use a new output directory. Fitted values can vary with hardware and library versions.

The selectors use the eight archived [private-memory checkpoints](private-results/). To use another set, supply the same `--source` directory to both training and probe commands.

```sh
python results/ownership.py --device cpu --out replication/ownership
python results/ownership_probes.py --device cpu --out replication/ownership
python results/score_ownership.py replication/ownership
python results/ownership_checks.py replication/ownership
```

The [replay builder](make_ownership_replay.py) and [plot builder](plot_ownership.py) accept an optional input directory and overwrite their respective HTML and PNG files. Use a disposable copy to regenerate them. See the [training code](ownership.py), [scoring code](score_ownership.py) and [extra checks](ownership_checks.py).

**Data key.** Each `equal-*.npz`, `unequal-*.npz` or `novel-*.npz` contains public sequence `x` as a five-bit integer, lamp `t`, individual noise indices `level`, sealed `answer`, author-ordered `code`, display-ordered `pair` and `route` (1 when A is on the right). The `actions` axes are memory condition, selection rule, pair, copy. Actions are −1 left, 0 indifferent, +1 right. Condition order is own four, exchange, fresh, erased, one, two, six, eight, exact. Rule order is forecasting, co-occurrence, similarity. The full reader table and prototypes are `risk` and `book`. The first 96 trials also include raw private traces, masks, drift, remnants and score differences. The `probes-*.npz` files preserve all primary choices under each extra transformation.

[Training](ownership.py) · [Feature interventions](ownership_probes.py) · [Scoring](score_ownership.py) · [Independent checks](ownership_checks.py) · [Replay builder](make_ownership_replay.py) · [Figure builder](plot_ownership.py)

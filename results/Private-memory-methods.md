# Private memory impairment · Methods and reproduction

[Results](Private-memory.md) · [Analysis plan](Private-memory-plan.md) · [Interactive replay](Private-memory-replay.html)

## Information flow

A fair binary target generates five independent flashes, each correct with probability 0.75. Two copies observe exactly the same ordered sequence. Each seed creates one trained observer and one vocabulary, shared by both copies. Hidden states are reset between trials. There is no accessible identity, timing or past-trial channel.

**Task learner.** A 16-unit GRU and a tanh projection produce an eight-component memory. We take half the difference between the projections of the input and its color inversion. This guarantees a sign reversal when colors reverse. We fit four times the mean memory activation as a binary logit with AdamW for 550 updates. Each run uses 65,536 simulated training sequences aggregated into the 32 possible ordered inputs, with one pseudocount per outcome.

**Private delay.** Independent zero-mean Gaussian disturbances affect each of the eight components. The ordinary standard deviation is 0.28 and the stronger one is 1.55. In the primary condition exactly one copy receives the stronger noise, assigned randomly and counterbalanced. Both decisions are then committed by testing whether the mean disturbed activation is positive. The two-bit note cannot cause an earlier answer. The separately drawn routing assignment is withheld from all models. Only the evaluation record contains identity, noise level, routing and truth together.

**Two-bit writer.** We sample 65,536 fresh noisy memory traces. The writer receives only the disturbed vector. It learns a vector quantizer with four prototypes by minimizing squared reconstruction error up to global sign and permutation of components. For each prototype compare the sorted vector and its sorted negative to the prototype. Find the closest prototype and orientation, then update each prototype to its assigned mean. We run 32 steps and keep the lowest unlabeled distortion of five initializations for each seed. The two-bit token is the chosen prototype number. Nothing optimizes the prototypes for error prediction. The task learner has seen targets, while the writer fit has no target, answer, correctness flag, impairment indicator, pre-noise reference or public sequence input. We designed the symmetries, noise process and two-bit channel. We inferred the four descriptive categories afterwards by splitting absolute prototype mean at 0.70 and population standard deviation at 0.80.

## Public and report readers

The prediction time is after commitment and before disclosure. All readers can use the public sequence and the known task and model. The public baseline is analytic. For k positive flashes, the posterior probability of lamp 1 is `p = 1 / (1 + 3^(5−2k))`. If the clean learned memory mean is m and each of the eight components has independent Gaussian noise with standard deviation σ, the chance of answering 1 is `q = Φ(m √8 / σ)`. Here Φ is the standard normal cumulative probability. The probability of error is `p(1−q) + (1−p)q`. For the primary public baseline, average the two q values with equal weights. We give this predictor the exact clean response to every sequence and the true distribution of disturbances.

**Common decoder.** After freezing the writer, generate 16,384 independent calibration traces per sequence and noise level, including a separate table reserved for the intermediate-level diagnostic. Estimate q for every (public sequence, symbol) by counting answers equal to 1, using one pseudocount of total weight centered on the analytic public estimate. The ordinary and stronger calibration draws are pooled for the primary decoder. Substitute the resulting q into the error formula. This explicit decoder is constructed for error forecasting. It does not learn the meaning of a self from scratch. It needs no realized error labels. It receives no current answer, author label, target, noise level or routing flag. Calibration and test trials are independent even though public sequences repeat.

**Peer-aware comparator.** The opposite copy has the complementary noise assignment. For a note from that copy, weight the public error under each possible assignment by the observed calibration frequency of the note under the opposite assignment. We use the same one-pseudocount convention. Conditional independence of the disturbances given the sequence and levels justifies this estimator. It lets the comparator exploit the pairing instead of blindly reading a donor note as its own.

**Answer-visible control.** When the actual decision is known, replace q with that binary value. Conditional on the public flashes, the independent disturbances and note have no additional relationship to the hidden lamp. This is a theoretical sufficiency result for this simulator. The stated Brier score is measured on the actual decisions.

## Evaluation

Eight runs with seeds 11, 22, 33, 44, 55, 66, 77 and 88 each contribute 131,072 pairs. For each seed the two copies keep their notes on 65,536 randomly assigned pairs and exchange them on the other 65,536. The delivered reports are decoded once and scored against both authors. The all-trial comparison additionally evaluates the alternative delivery on the same data. The Brier loss uses the actual initial mistake indicator. A smaller loss is better. The analytic check integrates over the possible true lamp values given the flashes and committed decisions. Observed and integrated public advantages were 0.003343 and 0.003349 respectively.

We average run-level scores equally. Intervals use the run-level mean plus or minus 2.3646 standard errors across eight independent training runs. They are descriptive, with no multiple-comparison adjustment. The independent-pair counts establish evaluation precision within each run. They do not represent a million independently trained networks. The plan and results entered version control together. Their order cannot be verified from that history.

The author-ranking analysis conditions on exactly one wrong copy. It assigns one point when the mistaken author wrote the higher-risk note, half for a tie and zero otherwise. Equal-severity comparisons use independent noise draws at 1.55. The unseen strength 1.05 is absent from task learning, writer fitting and the primary reader. For fixed-level controls we show both the original frozen decoder and a separate level-specific reader calibrated without using scored trials. The shared-perturbation control gives both copies the same realization. In the unreadable condition, writers can only see a pre-disturbance snapshot while the actual responses still use the private disturbance. The public predictor is optimal for reading such a snapshot. Its assigned zero improvement follows by construction. The frozen original reader's own-versus-other gap is also zero.

The extra within-severity donor reassignment, prototype descriptions and independent target-reversal analysis are exploratory. For the latter, a new independent reversal with probability u changes any known error probability e to `u + (1−2u)e`. Price simulations verify perfectly whenever predicted risk exceeds price, without changing any underlying reporting or prediction weights.

## Data dictionary

- [Raw primary scores](private-results/main.csv), [delivered notes by holder and writer](private-results/exchange.csv), [route averages](private-results/routing.csv), [seed intervals](private-results/summary.csv). The `held_ranking` field in the exchange file attributes risk to whoever holds the note. The `ranking` field in the routing file attributes risk to the writer. They complement each other on exchanged trials.
- [Memory controls](private-results/controls.csv), [matched donors and rankings](private-results/matched.csv), [price checks](private-results/prices.csv), [independent target noise](private-results/extra_noise.csv). In the controls table, `self_gain` uses the condition-specific forecast and `frozen_gain` uses the unmodified primary decoder.
- [Report frequencies](private-results/symbols.csv), [directional balance](private-results/polarity.csv), [public and report reading tables](private-results/reader.csv). Symbol numbers are local to a training run.
- Each `trials-SEED.npz` holds the clean trace table, four learned prototypes, calibration counts, noise levels, 128 pairs of primary trace examples and five test arrays. The 11 integer columns in each test array are the five-bit sequence encoded as an integer, true lamp, noise index A, noise index B, answer A, answer B, symbol A, symbol B, route (0 keep, 1 exchange), symbol delivered to A and symbol delivered to B. The `recall-SEED.pt` checkpoints contain model weights, codebook and calibration counts.

## Reproduction

From the repository root, check the cached experiment with NumPy. The checker works on temporary copies. It leaves the archived tables unchanged.

```sh
python verify.py private
```

For a fresh fit, install the [training dependencies](../requirements-train.txt), then run these commands in order from the repository root. Use a new output directory. Fitted values can vary with hardware and library versions.

```sh
python results/private_memory.py --device cpu --out replication/private
python results/score_private.py replication/private
python results/private_checks.py replication/private
```

The [replay builder](make_private_replay.py) and [plot builder](plot_private.py) accept an optional input directory and overwrite their respective HTML and PNG files. Use a disposable copy to regenerate them. See the [training code](private_memory.py), [scoring code](score_private.py) and [extra checks](private_checks.py).

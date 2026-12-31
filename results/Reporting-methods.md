# Reporting experiment · Methods and files

[Results](Reporting.md) · [Initial plan](Reporting-plan.md) · [Interactive replay](Reporting-replay.html)

## Information available

Each episode has a provisional binary answer, a chance p that it is correct, and source reliabilities a and b. The three probabilities are independent and fixed within an episode. Each history consists of 24 independent triples. The first entry Y is 1 when the original answer was correct. A source agrees with the proposed answer when its own prediction of Y is 1. Its prediction equals Y with its source reliability. Source errors are conditionally independent. The model sees a histogram of the eight possible triples. It receives no true probabilities or labels for the most useful source.

After writing, an independent case from that episode provides either no clue (20%), A's vote (40%) or B's vote (40%). The model operates in coordinates relative to the provisional answer. There is no need to store its identity in the two-bit code. Checking perfectly resolves the binary answer at the given cost. This is a new simulation, without a live partner or human data.

Training probabilities were drawn uniformly from 0.50, 0.55, …, 1.00. Test probabilities used 0.525, 0.575, …, 0.975. This is interpolation at new levels within the same family. Each of five seeds generated 16,384 independent ordinary histories, plus 4,096 pairs with p = 0.75, a = 0.975, b = 0.525 and their source-swapped counterparts. Swapping the two observed vote columns leaves the initial correctness history untouched. The exact pre-clue probability and the initial hit-count confidence comparator are identical in a pair. The unrestricted writer may produce slightly different estimates because it sees the entire history.

## Learning the symbols

1. A neural network maps the frequency histogram through layers of 64 and 32 units to three distributions. It predicts the outcome alone and the joint distribution of the outcome with each possible later source. It trains by cross-entropy on sampled future events for 2,600 AdamW steps of 1,024 episodes.
2. We freeze this network. For each of 32,768 training histories it estimates the joint distribution over later clue and correctness. The writer chooses a symbol minimizing the expected squared probability error of a future reader. For fixed symbol assignments, the best response in each clue condition is the estimated probability of a correct answer among the histories assigned to that symbol. We alternate these two steps 32 times. We use the best training objective among four initializations for two or four symbols and two initializations for larger alphabets. We keep all five training seeds. This is hard predictive quantization, an explicit optimization of a finite vocabulary. The loss specifies what information is useful. It leaves the assignments and responses open.
3. For each fitted writer, a separate fresh reader learns a symbol-by-clue table from 786,432 new training cases with one added example per binary outcome for smoothing. For the message-only condition the reader interface is just an integer and a later clue. No hidden state, raw count, unrounded probability, donor identity or hidden rate is carried over. Different bit capacities use separately optimized codes. The probability estimates in the report come from these fresh readers.
4. The confidence comparator uses contiguous bins of the number of earlier correct answers. We find optimal cut points for the empirical initial Brier loss by dynamic programming on 262,144 calibration examples. Its downstream reader also receives the later clue. The 8-bit confidence option saturates at 25 distinct counts. A hand-built two-bit comparator stores whether at least 18 initial answers were correct and which source had more hits. Ties favor A. Its readout integrates over the known training prior.
5. In the task controls, we refit the code with the objective placing all mass on no clue, only A or only B. The original history encoder and input format stay fixed. For comparability all reader tables are calibrated with all clues. The measured effects concern the code selected at training time.

For interpretation we align the four arbitrary symbol numbers separately within each run. We identify the highest no-clue estimate and the lowest estimate after a contrary A or B vote. These select three distinct symbols in every run. The fourth is the remaining symbol. Their descriptions are post hoc. We also check that the observed records have the corresponding source reliability. A variance fraction is one minus the mean squared residual after predicting estimated reliability from symbol means, divided by the variance of that estimate. We compute reliability estimates from a 24-trial binomial likelihood on the held-out probability grid. These descriptive statistics are computed in sample. They are not causal decompositions or units of information.

## Scoring

For answer probability q the three estimated costs are 1 − q for keeping, q for reversing and c for checking. The minimum wins. Ties favor an immediate answer and a probability tie favors keeping. We recompute all decisions at prices from 0.10 to 0.40 in increments of 0.05. The headline results use 0.20. The plan fixed the endpoints before fitting. The price grid and the forced-commitment diagnostic were analysis choices.

We integrate the fresh outcome and later votes exactly over their ten joint possibilities for each held-out history. At p = 0.75, a disagreeing 97.5%-reliable source gives probability 0.0714 that the proposal was correct. A disagreeing 52.5%-reliable source gives probability 0.7308. At price 0.20, reversing costs 0.0714 in the first case and the best unchecked answer costs 0.2692 in the second. Thus the correct actions are reverse and check. Without verification they are reverse and keep. The four-action criterion repeats that comparison for each source. Swaps use the original hidden rates and the same possible clues throughout.

The sample size for assessing training stability is five runs. Frequencies average across those runs, with much larger numbers of dependent decisions. A difference in decision frequency need not cause appreciable change in cost, especially near the boundaries. Numerical results are descriptive.

## Two distinct writing tests

**Action feedback.** We freeze the original encoder and writers. A 32-unit GRU receives the pre-report state, an action prompt and an emitted symbol or blank. It makes a second matched delay update. Its output network receives the new state and either the visible report or a blank. We train for 2,400 AdamW steps of 1,024 examples using nine randomly interleaved branches. One is a silent delay. Each of two tasks has an empty prompt, a neutral write sampled from another history, an own write hidden from the reader and a visible own write. We replay every possible action token from each pre-report state, then average the neutral comparison over all other records within the seed. This preserves the empirical symbol distribution. A passive write has no input to this update. We assert identity for a passive copy and for replaying the same token. Choosing a symbol in the external writer alone cannot modify the recurrent state by design.

**Production without feedback.** This follow-up was added after seeing the first test. For each seed, train separate recurrent networks of width 32 and 4 to preserve the original observer's predictive distribution. They also have a shared four-way head for reproducing the already learned symbol, the confidence-bin symbol, or an unrelated random tag. The five interleaved prompts are silence, learned symbol, confidence bin, copy tag and an unused prompt. The same random tag is in the input of every branch. All have one GRU step and the same downstream readout. We apply the classification objective only to the three reporting tasks. Its weight is 0.03 relative to the probability loss. The output bits are never fed back, so an effect is attributable to asking the trained state to serve a reporting task. Physically saving or deleting the output cannot have a separate effect here.

The training bank contains 65,536 histories. Each network trains for 1,900 AdamW steps of 1,024 examples. The matched zero-weight control uses identical initialization, prompts, data and tags. Its report accuracy is immaterial. The four- and 32-unit networks are separately trained architectures. The memory comparison is exploratory, depends on the chosen auxiliary loss weight, and does not specify the number of information bits in a real-valued hidden state.

## Files

- [Writer, reader and GRU training](reporting.py) · [Additional production test](report_formation.py) · [Scores](score_reporting.py) · [Interpretation and controls](interpret_reporting.py)
- [Performance and price changes](reporting-results/utility.csv) · [Raw codebook estimates](reporting-results/symbols.csv) · [Aligned symbols](reporting-results/meanings.csv) · [Variance fractions](reporting-results/information.csv)
- [Swapped paired records](reporting-results/paired.csv) · [Matched actions with verification](reporting-results/matched_actions.csv) · [Unrelated message swaps](reporting-results/switches.csv). In `paired.csv`, `right_both` is the forced-commitment score. In `matched_actions.csv`, `good_both` uses verification. Contrast loss columns show the first condition minus the second.
- [Recurrent feedback contrasts](reporting-results/writing.csv) · [Production contrasts](reporting-results/formation.csv) · [Production accuracy](reporting-results/emission.csv). The neutral rows in `utility.csv` use one cyclic donor per history. The primary writing table averages over all other donors.
- [Replay builder](make_reporting_replay.py) · [Plot builder](plot_reporting.py). The package includes the two sets of checkpoints and cached history and prediction arrays for all five seeds.

## Reproduction

From the repository root, check the cached experiment with NumPy. The checker works on temporary copies. It leaves the archived tables unchanged.

```sh
python verify.py reporting
```

For a fresh fit, install the [training dependencies](../requirements-train.txt), then run these commands in order from the repository root. Use a new output directory. Fitted values can vary with hardware and library versions.

```sh
python results/reporting.py --device cpu --out replication/reporting
python results/report_formation.py --device cpu --out replication/reporting
python results/score_reporting.py replication/reporting
python results/interpret_reporting.py replication/reporting
```

The [replay builder](make_reporting_replay.py) and [plot builder](plot_reporting.py) accept an optional input directory and overwrite their respective HTML and PNG files. Use a disposable copy to regenerate them. See the [training code](reporting.py), [scoring code](score_reporting.py) and [extra checks](interpret_reporting.py).

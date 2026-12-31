# Ownership · Analysis plan

The plan and results were committed together. The history does not establish their order. See the [result](Ownership.md) for outcomes and later checks.

The test asks whether an observer can pick its own past two-bit note from an unordered pair without an owner label, identity tag, copy-specific weights, stored token, or instruction to prefer its own. This is a test of source recognition based on a surviving memory. A successful match alone does not establish a concept of personal identity.

## Setup

Use the eight frozen recall networks and two-bit writers from the private memory experiment. On fresh trials the two copies see exactly the same public flashes. Both write from their own independently disturbed private traces. Later each receives the same public history, a damaged remnant of its own trace, and the two reports in random order. The raw original trace, original answer, label, source ID, noise level, routing metadata, codebook and stored report are unavailable to the selector. No updates at evaluation.

The main condition has both copies equally impaired (independent noise, standard deviation 1.55). Four of eight trace cells survive with new Gaussian noise of standard deviation 0.35. The reports and original answers precede this loss. The previous unequal-impairment regime is a comparison. Also test a new intermediate noise level, other retention amounts, erasure and replacement. Use seeds 11 to 88 in steps of 11, 65,536 fresh pairs per seed per main regime.

## Separate learning questions

1. **Incidental recognition.** Can choosing a useful note for predicting an earlier mistake lead to picking the author’s note? Train on the difference between the squared forecast losses produced by a shared frozen reader. Both predictions can be scored after the answer is resolved. Never train on who wrote which note. Measure forecasting utility separately.
2. **Unlabeled association.** Can the agent learn which symbols tend to occur with a later memory? Treat both reports from the episode equally as examples of co-occurrence. Compare them to notes from an independent episode with the same public evidence and noise regime. No answer, error or owner labels. Pick the candidate with greater learned association. This supplies a separate learning incentive for memory matching.

## Scoring

For each training objective separately, look for above-chance identification on distinct notes across all eight runs, including the subset with the same sealed answer. In that subset the two agents share both evidence and accuracy. The useful-note objective gives them the same payoff for a given note. Require an actual reversal under exchanging the private source, and disappearance of the advantage under erasure or unrelated equal-level memory. Do not credit success only on unequal impairment. Report nulls and mixed outcomes.

Report the fraction of pairs with distinguishable notes, distinct-note accuracy, accuracy with indistinguishable slots scored at chance, and the rates of both correct, both incorrect and selecting the same note. Count score ties as half. Audit candidate-order reversal and test an engineered similarity baseline. Show per-training-run results, with paired interventions on the same test cases. Training runs, not individual notes, are the replication units. Label additional tests exploratory.

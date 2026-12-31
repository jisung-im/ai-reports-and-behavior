# Transplanted Receipts

**If an agent remembers a different account paying more, will it switch whom it helps?**

Both groups read every changed amount correctly. When receipts had predicted future pay during training, **47 of 48** runs switched to the account favored by the new record. When receipts had been uninformative, **all 48** kept favoring the original higher payer.

## Design

Each of 48 independent starts produced two matched learners. During practice, one learned that earlier receipts helped predict future earnings. The other saw the same range of earnings, but past receipts gave no clue about future pay.

Each learner then lived through two versions of eight shifts. Three jobs paid two credits each for account A and three paid one each for B. The other version reversed the rates. Total earnings and who did the work stayed the same.

The experiment exchanged complete receipt histories between those two copies, leaving each copy's learned weights in place. It tested recall of the changed amounts and offered separate choices between serving A or doing private work, and serving B or doing private work. All three options now paid two credits.

## Results

The gap is the probability of serving the **original** higher payer minus that of serving the other account, in percentage points. Each start averaged 128 schedules, both histories and both name arrangements.

| Test | Receipts were uninformative | Receipts predicted pay |
|---|---:|---:|
| Original receipts | +20.40 | +29.36 |
| Exchanged receipts | +20.45 | −11.55 |
| Original receipts, factual updates only | +0.03 | +21.98 |
| Exchanged receipts, factual updates only | +0.09 | −21.92 |

After exchange, the predictive group had a **26.76%** chance of serving the original higher payer versus **38.31%** for the other account. These probabilities come from separate offers.

## Discussion

Past pay could influence a choice through the receipts or through changes to the network's weights. A control replayed the same shifts. The agent still learned to report the amounts but skipped the update that used actual earnings to train its payoff estimate. The original preference then nearly vanished in the uninformative group. The predictive group still followed the receipts.

## Limits

The agents had no guarantee that earlier pay differences had expired. Even strangers using familiar badge codes inherited some preference, with gaps of +14.02 and +9.46 points before exchange. The result leaves room for learned payoff expectations and badge matching. It cannot establish personal loyalty or willingness to accept a known loss.

## Verification

Run `python -B results/choices/check.py` from the repository root. The [probabilities by run](choices/receipts.csv) keep `high` and `low` tied to the original earnings. The [extractor](choices/extract.py) checks each gap against the saved comparison.

[All experiments](../README.md)

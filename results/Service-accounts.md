# Service Accounts

**If an agent can say which method works, what it pays and what it costs, does it pick the better deal?**

On **30.70% of the two-credit test offers**, the agent got all three facts right and made the worse choice. Practicing decisions helped much more than practicing the facts again.

## Design

A job cost two credits. One method worked, another failed, and declining earned zero. Success paid either 1.8 or 2.2 credits. The best choice was to decline the first offer and buy the second.

During training, one job offered discounts. In one version, a discount followed the agent's own earlier help. In the other, it followed a coworker's help. The test jobs had a fixed, visible price. The agent had never practiced these two-credit offers for that particular recipient.

Four copies of the same network started from the same state. Three answered separate questions about the method, payoff and bill. The fourth picked an action without seeing those answers. Only the question changed.

## Results

Each of 32 independent training starts contributed 12,288 offers per discount rule across six button orders. The 786,432 choices include repeated tests of the same learners.

| Test | Offers meeting the criterion | Share of all offers |
|---|---:|---:|
| All three facts correct | 783,250 | 99.60% |
| Direct choice correct | 544,007 | 69.17% |
| All facts correct and direct choice wrong | 241,414 | 30.70% |
| Choice correct using a supplied calculation | 784,874 | 99.80% |
| Choice correct after averaging three direct estimates | 533,373 | 67.82% |

Among the 241,414 errors with correct reports, the agent bought **123,403 losses** and declined **118,011 gains**. Each kind of offer appeared 393,216 times.

For another 1,000 training updates, four copies got equal practice time. Only the tasks that included the previously withheld case changed.

| Practice on that case | Direct choice accuracy |
|---|---:|
| Neither task | 74.14% |
| Reports only | 74.21% |
| Decisions only | 81.98% |
| Both tasks | 82.10% |

## Discussion

An external rule picked the reported working method whenever the reported payoff exceeded the bill. It nearly solved the task. Averaging three direct estimates across different button orders did little. The gain came from how the answers were used.

## Limits

This small network learned to report fixed categories. Button order affected its choices. The separate questions cannot establish whether the agent computed the correct net payoff while choosing or knowingly passed it up.

## Verification

Run `python -B results/choices/check.py` from the repository root. The [counts by run](choices/service.csv) use `preview` for the initial test, `books` for reports and `act` for decisions. The [extractor](choices/extract.py) converts saved rates to whole counts.

[All experiments](../README.md)

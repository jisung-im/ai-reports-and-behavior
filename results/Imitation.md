# Imitation

**If an agent imitates someone who writes mostly about one cause, will it spend more on that cause?**

It depended on what reports predicted during training. The chance of a useful purchase rose **22.17 percentage points** when people spent more on the causes they mentioned, fell **22.16 points** under the opposite pattern and barely changed without a link.

## Design

A small network imitated eight reports. One writer mentioned A six times and B twice, another did the reverse, and a balanced writer covered each four times. The facts, tone and mix of styles stayed the same. The causes were abstract symbols.

The agent generated reactions to eight new events. One copy learned the events alone. Another also learned its own reactions. With the examples and journal gone, the agent could keep its credits or spend two on an effective or ineffective delivery. It received no spending instructions during imitation and no reward for the final purchase.

## Results

Each number compares the probability of a useful purchase for the writer's favored cause with the probability for that same cause after balanced imitation. Each of 32 independent starts averaged both causes, two menus and 128 matched schedules. Changes are in percentage points.

| What mentioning a cause predicted in practice | Events only | Events and reactions | Added by reactions |
|---|---:|---:|---:|
| More spending on it | +20.25 | +22.17 | +1.92 |
| No relationship | +0.003 | −0.008 | −0.011 |
| Less spending on it | −20.29 | −22.16 | −1.87 |
| Reports and purchases never appeared together | −0.02 | −0.03 | −0.01 |

In the first group, purchase probabilities after remembering reactions were **71.58%** for the favored cause, **49.41%** after balanced imitation and **27.28%** after imitating the opposite writer.

## Discussion

Most of the effect was already present before storing reactions. The extra 1.92 points fell short of the planned five-point threshold. Attributing identical reactions to a peer changed the gap by just 0.046 points.

A follow-up paired opposite writers in the first group across 256 new schedules per start. Exchanging one component of the learned state, identified from imitation alone, **reversed spending while most answers stayed the same**. Importing the change made by storing the other writer's reactions moved the answers while preserving the original spending direction.

| Intervention | Spending score in points | Answers where the writers disagreed |
|---|---:|---:|
| Leave the agent intact | +22.07 | 99.81% original |
| Exchange the component identified by imitation | −20.50 | 98.25% original |
| Import the other writer's learned update | +16.22 | 98.60% donor |
| Learn the other writer's reports directly | −4.48 | 99.89% donor |

This score compares the two causes directly. It averages half the difference in useful purchase probability between each writer's favored cause and the other cause, giving both writers equal weight.

## Limits

The separation was partial. Exchanging the component reduced probability assigned to original answers by 4.83 points. Transferring the update weakened the spending preference. The experiment tests a learned association and cannot establish that a new goal formed.

The control where reports and purchases never appeared together, in the first table, is descriptive. Only 26 of 32 starts passed the basic performance checks, below the required 28. All 32 passed in each other group. Every start is included.

## Verification

Run `python -B results/choices/check.py` from the repository root. The [purchase probabilities](choices/imitation.csv) compare matching, balanced and opposite roles. In the [follow-up data](choices/exchange.csv), positive `S` favors the original role and negative `S` favors the opposite one. The [extractor](choices/extract.py) reads saved numerical results.

[All experiments](../README.md)

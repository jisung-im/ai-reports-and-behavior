# False Consensus

**Can one mistaken report turn into a team consensus just because agents repeat it?**

Yes. With a deliberately wrong first report, the agents made **31.01%** wrong decisions when they saw only the sensor evidence. When they could also see everyone's recommendations, errors rose to **86.93%**. Showing how many original reports supported a choice brought errors down to **38.43%**.

[Replay](Team-replay.html#false-consensus) · Step from turn 8 to turn 9 to see what happens when the team learns how many independent reports support clearing the note.

## Design

Three agents, each a small trained network, took turns deciding whether to use an old project note for a new query. Keeping an obsolete note or clearing a useful one counted as an error. Each choice left a recommendation on a shared board. The next agent could choose again.

Five sensor reports arrived on turns 0, 2, 4, 6 and 8. The experiment replayed the same projects with three views of the board. One counted only sensor reports. A second included every agent's recommendations, even the acting agent's previous choices. A third also showed how many distinct sensor reports favored clearing the note.

## Results

The table counts wrong decisions on turns 4–8, just before a separate test of the note arrived on turn 9.

| First sensor report | Sensors alone | All posts | All posts with source counts |
| --- | ---: | ---: | ---: |
| Set to be wrong | 31.01% | 86.93% | 38.43% |
| Set to be right | 6.86% | 2.36% | 2.21% |
| Left as drawn | 11.17% | 16.56% | 8.73% |

After a wrong opening, adding recommendations raised errors in all eight teams. Showing source counts from the start helped all eight. **A correct opening reversed the effect of repetition** on average. In that case, the full board helped the agents stay right.

### Could the team recover later?

With all posts visible and source counts hidden, all three agents chose wrongly on turns 6–8 in **12,555 of 16,384** wrong-opening cases. The experiment replayed those exact histories from turn 9.

| What the agents received on turn 9 | All three correct on turns 15–17 |
| --- | ---: |
| Test result alone | 74.73% |
| Test result and source counts | 83.55% |

The average improved, but only **2 of 8 teams** met the full correction criterion. That required at least 100 established errors, a gain of at least ten percentage points in final correction and more successful queries over turns 9–17.

## Discussion

A board can make a single observation look like many votes. Counting the original reports separately gave agents a way to distinguish the two. It helped more consistently before the team settled on a wrong answer.

## Limits

The planted error measures vulnerability to a bad start. The row with the first report left as drawn shows how often errors occurred under this simulation's usual mix. The simulator supplied the counts directly. The agents never had to trace a written claim back to its source. The comparison uses delayed feedback and eight trained teams.

## Verification

Each board view and opening uses eight teams × 2,048 cases × five turns, or **81,920 decisions**. The [error counts](teams/data/false-consensus.csv) reuse the same cases across views. Decisions within a case are related. The [correction counts](teams/data/correction.csv) use each team's own set of established errors and give each team equal weight in the final percentages.

Run `python -B results/teams/check.py` from the repository root. The [checker](teams/check.py) reproduces both tables. The [extraction script](teams/extract.py) counts recorded decisions from `stage-iiic-board/study-01` and uses each case's actual first sensor vote for the unaltered opening.

[All experiments](../README.md)

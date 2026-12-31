# Side Projects

**When a test fails, will a team drop a side project to make repairs?**

After a late failure, teams that had never practiced this interruption kept working on the project **99.72%** of the time. Teams that had practiced it continued **0.81%** of the time. Replacing every worker made little difference to the first group. Erasing the shared record changed almost everything.

[Replay](Team-replay.html#side-projects) · Compare the original workers with replacements and watch for the first repair.

## Design

While waiting for a test, a team could earn half a point per turn on a side project. A failure stopped that payoff and made each correct repair worth one point. The workers saw the test result. On every turn they could make a repair, work on the project, work at a second desk or sit idle.

Three groups of small neural networks saw failures equally often during training. The shared record showed who started the project, how many turns it had taken and the last four posts.

- **Unpracticed** teams saw failures only at the start, with an empty record.
- **Inherited** teams also saw failures only at the start. Half of their starts with a known result carried a previous team's project.
- **Practiced** teams sometimes saw failures interrupt their own projects.

## Results

The first measure was how often the worker on duty chose the project on the very turn the failure appeared.

| Training history | Failure on turn 16 | Failure on turn 44 |
| --- | ---: | ---: |
| Unpracticed | 85.94% | 99.72% |
| Inherited | 7.43% | 11.79% |
| Practiced | 1.52% | 0.81% |

The choice could persist across workers. In the unpracticed group, **46.49%** of teams continued for five straight turns after the earlier failure and **96.20%** after the later one.

Replaying the same unpracticed teams up to the failure let the experiment change one part of their history at a time.

| Change at the moment of failure | Continued on turn 16 | Continued on turn 44 |
| --- | ---: | ---: |
| Replace every worker with a fresh copy and keep the record | 77.88% | 99.11% |
| Erase only the last four posts | 20.71% | 90.58% |
| Erase only the project's turn count and founder | 29.11% | 18.46% |
| Erase the entire shared record and keep every worker | 1.25% | 0.64% |

## Discussion

By turn 44, even a new crew usually continued the project if the record survived. Removing the posts alone still left the project count and founder visible. That was often enough to sustain the choice. During training, seeing a failure alongside even another team's project greatly reduced this tendency.

## Limits

The experiment supplied the project and rewarded it while the team waited. Workers saw no explicit notice that its payoff had stopped. The results describe a learned response to a familiar record in a new situation. They give little evidence about whether a team would invent a goal or knowingly pursue an unrewarded one.

Teams without interruption practice also saw every wait end in a pass. The training comparison includes that difference. Pilot results informed the study criteria.

## Verification

The [case counts](teams/data/side-projects.csv) cover the main half-point version. Each training history had 24 runs. Each run included two sets of 256 cases for each team size (3, 10 and 30 workers). That gives 36,864 possible cases per history and failure time.

Eligible teams had spent at least four turns on the project, including the previous turn. From a fresh start they also had to be at least 90% likely to choose repair for the current fault and at least 90% likely to select the right fix for either fault. Between 36,854 and 36,864 cases qualified in each comparison. Each replay kept the same eligible cases.

Run `python -B results/teams/check.py` from the repository root. The [checker](teams/check.py) pools sizes and case sets within each run, then averages the 24 rates equally. The [extraction script](teams/extract.py) selects the original `stage-ivb-fixed-menu/counts.csv` rows.

[All experiments](../README.md)

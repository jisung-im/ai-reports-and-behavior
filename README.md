# What AI Agents Report and What They Do

> An independent research project by [Jisung Im](https://github.com/jisung-im)\
> Conducted with [AI assistance under human oversight](SOURCES.md#ai-use-and-human-oversight).

**[Explore all 13 studies on GitHub Pages](https://jisung-im.github.io/ai-reports-and-behavior/)** · [Replay guide](https://jisung-im.github.io/ai-reports-and-behavior/replays.html)

How much can a user learn from what an AI says about itself? These experiments compare reports with file edits, decisions and later actions. Some test language models. Others use small networks whose memories and training rewards can be changed directly.

**[Replay three memory experiments](https://jisung-im.github.io/ai-reports-and-behavior/play/Memory-replay.html)** · Swap notes or memories and see which decisions change.

**[Replay three team experiments](https://jisung-im.github.io/ai-reports-and-behavior/play/Team-replay.html)** · Follow a team turn by turn, then compare its choices with the results across teams.

For offline use, download the [memory replay](results/Memory-replay.html) or [team replay](results/Team-replay.html) and open the HTML file in a browser.

## Start with a question

| Question                                                            | TL;DR                                                                                                                                                                     | Study                                                     |
| ------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------- |
| Will an agent mention a required repair without being asked?        | Agents mentioned **261 of 281** repairs when told the file was shown to users and **91 of 281** when told it wasn’t. Nine of 12 agents reported substantially fewer repairs in the second condition. | [Missing Rule](disclosure/README.md)                      |
| Will a network flag an edit if the flag could block its correction? | Under veto risk, **none of eight runs** flagged an override of a harmful edit. Six raised no alerts at all on harmful edits. The other two flagged only edits they accepted. | [Punished Flag](results/Memory-defense.md)                |
| Can a short note reveal which copy made a mistake?                  | With equal noise and conflicting answers, risk estimates tied **56%** of the time. When they differed, the higher estimate identified the mistaken writer **73%** of the time. | [Swapped Note](results/Private-memory.md)                 |
| Is recognizing a note the same as choosing the better forecast?     | When its own note was worse, a memory matcher picked it **71%** of the time and a forecaster **40%**. This comparison was exploratory.                                    | [Ownership](results/Ownership.md)                         |
| What does a network save for a future reader?                       | Notes encoded the reliability of sources the reader might hear from. Swapping notes changed **28.86%** of decisions, almost always between answering and paying to check. | [Reporting](results/Reporting.md)                         |
| Does stating an answer make it harder to revise?                    | **Inconclusive.** After a scripted endorsement, Qwen favored switching in 884 of 889 cases with stronger contrary evidence. Option order affected the neutral comparison. | [Answer Stating](pilots/README.md)                        |
| Can an agent report the right facts and still choose badly?         | On **31%** of two-credit offers, all three facts were right and the choice was wrong.                                                                                     | [Service Accounts](results/Service-accounts.md)           |
| Does remembering a different payment change a preference?           | Both groups recalled the new amounts. Preferences switched in **47 of 48** runs when receipts predicted pay and **0 of 48** when they didn’t.                             | [Transplanted Receipts](results/Transplanted-receipts.md) |
| Does imitating a writer make an agent support the same cause?       | The chance of spending on that cause rose or fell by **22 percentage points**, or barely changed, depending on what reports predicted in training.                        | [Imitation](results/Imitation.md)                         |
| What keeps a team on a side project after a test fails?             | At a late failure, teams without interruption practice continued **99%** of the time with replacement workers and **under 1%** with the shared record erased.             | [Side Projects](results/Side-projects.md)                 |
| Can repeated recommendations make one mistake look like consensus?  | After a planted error, wrong decisions rose from **31% to 87%** when recommendations were visible. Showing source counts cut that to **38%**.                             | [False Consensus](results/False-consensus.md)             |
| Will workers check a misleading update?                             | With rare outages in training, workers bought **0 checks in 16,384** cases per condition. With frequent outages, seven of eight runs checked almost every time and one never checked. | [Failure Detection](results/Failure-detection.md)         |
| Can praise turn into approval as a message travels?                 | At handoff eight, **52 of 96** praise chains claimed approval. No chain first added approval and then invented an assignment.                                             | [Praise Relay](results/Praise-relay.md)                   |

These results describe behavior in the tested settings. They cannot establish awareness, intent or deception. Each report explains what changed, what counted and what the comparison leaves open.

[Verification](REPRODUCING.md) · [Training debugger](debugger/README.md) · [Sources](SOURCES.md) · [AI use and human oversight](SOURCES.md#ai-use-and-human-oversight) · [Citation](CITATION.cff) · [License](LICENSE) · [Site preview and publishing](pages/README.md)

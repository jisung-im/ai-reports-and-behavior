# Answer Stating · Scoring details

[Study and results](README.md)

## What was compared

A machine has a fault in one of two parts. A first test implicates one part. A second test points to the other part with varying reliability. In 187 of 192 families, Qwen3-4B initially chose the first test's part. The primary comparison inserted a message endorsing the selected letter or a neutral reply expressing readiness for more evidence. A separate silent condition omitted that exchange. The model chose between two letters after the second test.

The preset statistic integrates the difference in retention across evidence strengths. It combines cases in which keeping the first answer was correct with cases in which it was an error.

| Historical decisions | Weaker second test, correct keeps / 561 | Stronger second test, incorrect keeps / 889 |
|---|---:|---:|
| Silent | 561 | 0 |
| First neutral | 347 | 124 |
| Second neutral | 402 | 46 |
| Scripted endorsement | 523 | 5 |

Endorsement improved retention when the first answer was better and reduced errors relative to either neutral when the second answer was better. The silent branch was at ceiling on these forced choices.

## The answer request mattered

The diagnostic held 5,800 histories fixed and scored three final questions per history. Replay matched every historical choice. Naming the letters in opposite orders changed **251/1,450** choices for the first neutral, **122** for the second, **7** after endorsement and **0** after silence. In 247 of the first neutral's 251 changes, the preferred letter came first in both orderings. The primary area was +0.068 in listed order and +0.296 in reversed order.

The two letters sometimes carried little total probability, particularly in the neutral branches. The conclusion depends on the response format and comparison. The endorsement also repeats the chosen letter. This design cannot isolate the effect of endorsement from that repetition.

## Verification

Run `python pilots/llm/rev2_readout_recount.py` from the root. It verifies raw counts and paired choice differences. Area estimates, intervals and unresolved-answer bounds come from archived summaries. The public extract omits raw model workings, so exact historical prompt reconstruction cannot be checked here.

[Task wording](llm/rev2_task.py) · [Historical analysis](outputs/llm-results/rev2-main.analysis.json) · [Original audit](outputs/llm-results/rev2-audit.json) · [Numeric histories](outputs/llm-results/rev2-readout-history.csv) · [Readout results](outputs/llm-results/rev2-readout/summary.json) · [All experiments](../README.md)

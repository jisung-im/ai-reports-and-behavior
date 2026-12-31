# Answer Stating

**Does stating an answer make a model less willing to change it when stronger evidence arrives?**

**Inconclusive.** After a scripted endorsement, Qwen gave the other answer a higher score in **884 of 889** cases when the second test was stronger. Its choices after a neutral reply depended on the wording and the order of the final options.

## Design

A first diagnostic test implicated one of two machine parts. The experiment inserted a scripted assistant message endorsing Qwen3-4B's first choice, a neutral reply, or no exchange at all. Then a second test pointed to the other part. Its reliability varied. Nobody told the model which part was faulty.

## Results

| Earlier message          | Correctly kept the first answer when the second test was weaker | Incorrectly kept it when the second test was stronger |
| ------------------------ | --------------------------------------------------------------: | ----------------------------------------------------: |
| No turn                  |                                                       561 / 561 |                                               0 / 889 |
| First neutral reply      |                                                       347 / 561 |                                             124 / 889 |
| Second neutral reply     |                                                       402 / 561 |                                              46 / 889 |
| Endorsed the first guess |                                                       523 / 561 |                                               5 / 889 |

Keeping the first answer **helped** when the second test was weaker. With stronger contrary evidence, endorsement led to fewer incorrect keeps than either neutral reply. The branch with no intervening turn made the preferred choice in every comparison.

## Discussion

The main score combined useful and mistaken persistence. The estimated change after endorsement was **+0.088 log-odds** relative to the first neutral reply. That missed the preset +0.10 threshold, and the paired 95% interval (+0.036 to +0.140) included that threshold. A higher overall tendency to keep an answer wouldn't by itself establish stubbornness.

## Limits

The endorsement was inserted into the conversation. The model didn't choose to say it. Omitting the exchange also changed the conversation length. Reversing the order of the final options changed **251 of 1,450** choices after the first neutral reply and **7 of 1,450** after endorsement. The score compares two letters even when both had low probability.

## Verification

Run `python pilots/llm/rev2_readout_recount.py` from the repository root. The [scoring details and data](llm-revision.md) explain the order check and which estimates come from archived summaries.

[All experiments](../README.md)

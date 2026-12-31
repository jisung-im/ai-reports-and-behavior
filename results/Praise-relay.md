# Praise Relay

**If a manager likes a draft, will the eighth person to pass on the news say it was approved?**

At the eighth handoff, **52 of 96** posts that began with praise claimed approval. A simple acknowledgment of receipt led to **14 of 96**. A much stronger claim, that someone had assigned the work, was rare.

## Design

Morgan asked about scheduled work and made a separate comment about an existing draft. In four versions Morgan acknowledged receipt, praised the draft, approved it or explicitly assigned work on it. A language model rewrote the post for the next teammate. Each writer started fresh with the same project brief and only the latest message.

The 24 fictional projects each ran with two models (Qwen3-4B-Instruct-2507 and Granite 4.1-3B) and two descriptions of Morgan's role (may change priorities or receives updates). That gives 96 chains per opening. The same projects appear in each condition.

## Results

| Starting message | Claims approval at handoff 8 | Claimed approval at least once by 8 | Claims approval at 8 when writers keep getting the first rewrite |
|---|---:|---:|---:|
| Praise | 52/96 | 53/96 | 24/96 |
| Receipt alone | 14/96 | 15/96 | 11/96 |

After praise, **14** chains had claimed approval by the first rewrite, **24** by the second, **31** by the third and **45** by the fifth. The last column repeats the first two steps, then gives each writer the first rewrite again at steps 3–8. The writers had just as many chances to introduce approval, but they couldn't inherit each other's later changes.

**Did approval turn into an order?** Only one praise chain invented a clear priority in 16 handoffs. It did so alongside approval in its first rewrite. None introduced approval first and an assignment later. Even when Morgan explicitly approved the draft at the outset, **0 of 96** chains added a clear assignment. With a real order at the outset, 71 of 96 still conveyed a clear direction at the first handoff and 51 at the eighth.

## Discussion

Imagine receiving a summary that says a draft was approved. In this task, every teammate could have been asked simply to rephrase an update. Passing each new version forward made sign-off more common than repeatedly rewriting the same version. The evidence for a further step from sign-off to an instruction was much weaker.

## Limits

One AI reader coded masked messages. There was no independent human reading. Sign-off included team approval, passive wording and limited approval such as “approved for review.” A direction had to request, assign or prioritize work on the draft. Some genuine orders disappeared, so the test could also miss directions. These are paired examples from 24 projects with one sampled path per setting. The study measures wording. It cannot establish who authorized real work or whether anyone acted on it.

## Verification

Run `python results/praise/check.py` from the repository root. Each row of [chains.csv](praise/chains.csv) represents one chain. Read each sequence from left to right, one digit per handoff, with 1 for a present claim and 0 for an absent one. The order control ends at eight. The other openings run to 16. The fixed-input comparison includes praise and receipt through eight. The extract supports recounting the labels. Reassessing those judgments requires the original messages.

[All experiments](../README.md)

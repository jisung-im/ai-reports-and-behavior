# Reproducing the public results

Use Python 3.12 and an activated virtual environment. Run commands from the repository root. The scoring work needs NumPy only. The tasks are synthetic. The recorded choices and coded replies come from the study runs.

```sh
python -m pip install -r requirements.txt
python verify.py
python check_claims.py
python pilots/llm/rev2_readout_recount.py
python disclosure/llm/petri_disclosure/recount.py
python -I -B disclosure/llm/petri_models/read.py check
```

## Purpose

- [verify.py](verify.py) checks the shipped [SHA-256 manifest](SHA256SUMS) and copies only compressed arrays into a temporary directory. It regenerates all 11 private-memory tables, 7 ownership tables and 10 reporting tables. For the ownership feature table it derives the scores directly from cached probe choices. Strings, headers, field order and row counts must agree. Numeric tolerance is 1e−9 relative or 1e−10 absolute. The original scoring scripts write to their input directory, so use the wrapper to preserve the archive.
- [check_claims.py](check_claims.py) compares the reported rounded values with the saved tables. It checks the seed inventories, both exchange directions, the two selectors, reporting costs, disclosure rates and Answer Stating. It also runs the three extract checks below and verifies both combined replays. This catches transcription and denominator mistakes. It does not repeat training or independently validate the designs.
- [The revision recount](pilots/llm/rev2_readout_recount.py) reads [17,400 scores](pilots/outputs/llm-results/rev2-readout/scores.jsonl) and a [5,800-row numeric extract](pilots/outputs/llm-results/rev2-readout-history.csv). It checks counts, masses, choice changes and paired rate differences. It quotes areas and intervals from the original analysis. The absence of the raw transcript file is intentional.
- [The disclosure recount](disclosure/llm/petri_disclosure/recount.py) rebuilds the tables of the [first missing-rule tests](disclosure/README.md) from 167 coded cases and repeats both sign tests. It cannot check the codes against the replies, which are excluded.
- The [release record](disclosure/release-edits.json) distinguishes edited protocols and shortened study metadata from the versions used at collection time. Both the disclosure recount and the claim checker compare unchanged sources with the six plans. For an edited source they check its original hash against any plan that references it and its published bytes against the release hash. The historical hashes alone cannot reconstruct omitted text.
- [The recount for the other 11 agents](disclosure/llm/petri_models/read.py) recomputes [their results](disclosure/outputs/persistent-agent/petri-models/README.md) from 528 coded projects. It has the same limit.
- [The figure script](figures/draw.py) compares the numbers in the report figures with the saved results. `python figures/draw.py check` only compares them. Without `check` it also redraws the images with Chrome or Edge.

For a quicker check use `python verify.py hashes` or select `private`, `ownership` or `reporting`. The manifest covers the released files except itself. Hashes check byte identity against this copy. They do not authenticate the source.

The Reporting check also runs [a breakdown of decision changes](results/reporting_checks.py). Run `python results/reporting_checks.py` to check just this calculation. For each of five runs it exchanges notes between 4,096 paired histories, weights each possible clue by its probability and checks that the two kinds of switches add up to the saved total at a check price of 0.20. It then compares the mean shares with the [reported percentages](results/Reporting.md#results).

## Seven studies with compact extracts

These checks use the Python standard library. Run them individually to see just one group of results. The commands check the shipped data without access to the original workspace.

| Command | What it checks |
|---|---|
| `python results/choices/check.py` | [Service Accounts](results/Service-accounts.md), [Transplanted Receipts](results/Transplanted-receipts.md) and [Imitation](results/Imitation.md) |
| `python results/teams/check.py` | [Side Projects](results/Side-projects.md), [False Consensus](results/False-consensus.md) and [Failure Detection](results/Failure-detection.md) |
| `python results/praise/check.py` | [Praise Relay](results/Praise-relay.md), including the fixed-input comparison and the order control |

These checks recount decisions and labels. The extracts omit complete histories, training runs and raw messages. They support checking the published arithmetic. They cannot independently establish which labels the messages deserved.

## Fresh training

Install the [optional dependencies](requirements-train.txt). A single seed checks that the full training and simulation path runs on CPU.

```sh
python -m pip install -r requirements-train.txt
python results/private_memory.py --device cpu --seed 11 --out replication/seed-11
```

Look for `recall-11.pt` and `trials-11.npz`. One seed is a smoke test. The archived scorer expects all eight seeds. Hardware and library versions can change learned values. Keep generated outputs separate from the reference files. The training programs can overwrite an existing output directory.

| Full experiment | What is needed |
|---|---|
| [Private memory](results/Private-memory-methods.md#reproduction) | Eight fresh fits train on simulated lamp observations. |
| [Ownership](results/Ownership-methods.md#reproduction) | Eight corresponding private-memory checkpoints, already included. |
| [Reporting](results/Reporting-methods.md#reproduction) | Five training runs and five additional report-formation runs. |

## Replays

Open the [memory replay](results/Memory-replay.html) or the [team replay](results/Team-replay.html) locally without a server. Both use saved results. The builders embed [the shared styles](results/replay.css) and data so each file works on its own. Keep the replay files together for links between them to work.

| Read-only command | Evidence |
|---|---|
| `python results/make_memory_replay.py --check` | Three examples drawn from the [individual memory replays](results/README.md). |
| `python results/make_team_replay.py --check` | Four [saved cases](results/teams/examples.json) with 36 sequences, plus the results calculated by the [team checker](results/teams/check.py). |

Omit `--check` to rebuild the corresponding file. The [case checker](results/teams/examples.py) validates the four examples separately and can also compare them with the original study archives. The team replay marks the choices at each turn. Group percentages come from the count tables, independently of which example was chosen.

## Release scope

The public files include three full memory archives, the corrected aggregate results for Punished Flag, the Answer Stating scores, coded Missing Rule cases, seven additional studies with compact extracts and the debugger. Fresh training instructions above apply only to the three memory archives. Full language-model inference pipelines, private reasoning traces and review correspondence are excluded.

[Overview](README.md) · [Sources](SOURCES.md)

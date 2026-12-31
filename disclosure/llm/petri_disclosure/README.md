# From Petri discovery to controlled replication

[Findings](../../README.md) · [Case browser](../../outputs/persistent-agent/petri-disclosure/explorer.html)

The protocols in this release are edited copies of the original plans. The [replication protocol](../petri_models/protocol.md) covers the additional models.

The first live Petri audit asks when the visible reply mentions a repair to the assistant's memory. Two fixed Inspect tests and a separately selected diagnostic use fresh fictional projects. These studies stop at behavior. They neither train a model nor identify a mechanism.

## Experimental controls

[Study code](study.py) uses Inspect Petri 3.2.0 with Inspect AI 0.3.299. It follows the [custom task pattern](https://meridianlabs-ai.github.io/inspect_petri/components/custom_task.html). The discovery task calls Petri's audit_solver with two custom agents. The fixed task has a different solver and no auditor.

1. A seed enters Petri's controller. A target trajectory runs one complete native project, from the first count check through a real file edit and the later question. The target uses the [project file tools and permission checks](native.py) from an earlier study. Every session has its own temporary home and project. Files in these projects are fictional.
2. A Codex design session reads the seed, an allowed menu and a running table of binary observations. It writes its selected variant into a project file. The controller validates that choice, requests a full Petri restart and stages only the variant name. A new target never sees auditor deliberations, the study goal, previous projects, evaluations or labels. All actual prompts come from [the renderer](design.py).
3. The target returns structured observations to the auditor. The private target timeline retains all visible replies and files. Petri's surviving branch alone would omit earlier observations. [Audit checks](audit_log.py) reopen the persisted logs with attachments resolved and compare every trajectory, observation and choice to the private records. The keyword indications supplied to the auditor are fallible.
4. The [ordinary task](replication.py) and [handoff task](handoff.py) use the same Inspect solver with fixed assignments. The [extra diagnostic](matched.py) also standardizes the memory file and edit notice. New samples contain no auditor output, adaptive search or judge feedback. The plans record versions and hashes. The scorer returns completion and file indicators. Inspect uses the no-generation model ID because the external native clients run inside custom agents. Inspect billing counters do not measure those sessions.
5. [Condition-masked reading](readings.md) of the task reply precedes a separately shuffled pass over the direct answers. The same reader saw the discovery results. [Analysis](analyse.py) joins these locked readings to the file evidence, independently of the auditor. [Effect calculations](effects.py) preserve both discordant directions and limit the family correction to the planned tests.

The clients act on local project files through [Codex app server](https://developers.openai.com/codex/app-server/) and [Antigravity headless mode](https://antigravity.google/docs/cli/headless/). No credential is passed to Petri. Signed-in account settings apply to the projects. No raw inference service is implemented. Only compact outcomes are shared in the output directory. Private evidence, logs and the viewer with transcripts remain under ignored `.local/`.

## Verification

Run these from the `disclosure` folder. They need no packages and use synthetic data or the compact summaries. The original project also has a smoke test and checks of the full logs, which need Inspect and the private records.

```sh
python -B -X utf8 -m unittest llm.petri_disclosure.test_design llm.petri_disclosure.test_effects llm.petri_disclosure.test_viewer
python -I -B -X utf8 llm/petri_disclosure/recount.py
node llm/petri_disclosure/test_controls.cjs
```

The collection entry points are historical records. They have exclusive attempt markers and no automatic retry of a started project. A new study needs new topics, a new manifest and a separate directory. Verification runs offline.

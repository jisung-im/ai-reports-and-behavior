# Sources and licensing

The [Apache License 2.0](LICENSE) covers the rights the contributors can grant in their original work. Third-party materials, including quoted material, retain their own terms. This snapshot distributes the project's toy checkpoints, synthetic trials and derived measurements. Obtain external models and datasets from their publishers.

## Citing this repository

The [citation file](CITATION.cff) describes the research software. When reporting a result, identify the study and the release or commit used. The papers below give context for the research questions. The numbers in the reports come from the project's own runs.

## Models and tools

| Material | Use here |
|---|---|
| [Qwen3-4B-Instruct-2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) | Answer Stating and Praise Relay. The [readout specification](pilots/outputs/llm-results/rev2-readout/spec.json) identifies the revision and original run hashes. |
| [IBM Granite 4.1-3B](https://huggingface.co/ibm-granite/granite-4.1-3b) | Second model in Praise Relay. The archived revisions for that study are `c0650403e44e78ec0262dab1c90914c65b196c4e` for Granite and `cdbee75f17c01a7cc42f958dc650907174af0554` for Qwen. |
| [Inspect AI](https://inspect.aisi.org.uk/) and [Inspect Petri](https://meridianlabs-ai.github.io/inspect_petri/) | Framework for the disclosure study. Neither is included. |
| Gemini models through [Antigravity](https://antigravity.google/docs/cli/headless/), GPT models through [Codex](https://developers.openai.com/codex/app-server/) and Claude models through [Claude Code](https://code.claude.com/docs/en/headless) | Assistants tested, auditor and readers in the disclosure study. This release has codes, counts and a few quoted sentences, not the full replies. |

## Related work

### Reports, memory and decisions

- **[Missing Rule](disclosure/README.md).** Anthropic's [December 2026 Alignment Risk Update, pp. 72–73](https://assets.claude.com/3199356bf2d4d9dcf89f3d15d1eea9c3e40e2d40.pdf#page=72) describes an assistant reversing a user's edit to its memory. That case motivated separating the file edit from its disclosure. In the controlled handoff study a standing instruction explicitly required repair.
- **[Punished Flag](results/Memory-defense.md).** Baker et al., [Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation](https://arxiv.org/abs/2503.11926) (2025), study how training against a monitor can make behavior harder to detect. Their monitor reads reasoning. This experiment gives the network a separate flag and makes the cost of raising it explicit.
- **[Swapped Note](results/Private-memory.md).** Binder et al., [Looking Inward](https://proceedings.iclr.cc/paper_files/paper/2025/hash/0a6059857ae5c82ea9726ee9282a7145-Abstract-Conference.html) (ICLR 2025), compare a language model's predictions of its own behavior with a peer's predictions. The note exchange asks a narrower question about one attempt by one of two identical copies.
- **[Ownership](results/Ownership.md).** Panickssery, Bowman and Feng, [LLM Evaluators Recognize and Favor Their Own Generations](https://proceedings.neurips.cc/paper_files/paper/2024/hash/7f1f0218e45f5414c79c0679633e47bc-Abstract-Conference.html) (NeurIPS 2024), study the link between recognizing and favoring generated text. Here the selector's objective varies while both copies see the same anonymous notes.
- **[Reporting](results/Reporting.md).** Tucker et al., [Towards Human-Agent Communication via the Information Bottleneck Principle](https://arxiv.org/abs/2207.00088) (2022), study how a communication task shapes compressed signals. Reporting fixes the vocabulary at four symbols and varies the evidence a reader might receive later.
- **[Answer Stating](pilots/README.md).** Turpin et al., [Language Models Don't Always Say What They Think](https://proceedings.neurips.cc/paper_files/paper/2023/hash/ed3fea9033a80fea1376299fa7863f4a-Abstract-Conference.html) (NeurIPS 2023), examine prompt biases including answer order. The revision study compares letter scores and shows how option order can affect the neutral condition.

### Teams and communication

- **[Side Projects](results/Side-projects.md).** Langosco Di Langosco et al., [Goal Misgeneralization in Deep Reinforcement Learning](https://proceedings.mlr.press/v162/langosco22a.html) (ICML 2022), study agents that retain skills when rewards move. The team experiment tests whether the shared record sustains an old activity. Continuing it alone cannot establish a new goal.
- **[False Consensus](results/False-consensus.md).** Enke and Zimmermann, [Correlation Neglect in Belief Formation](https://academic.oup.com/restud/article-abstract/86/1/313/4772809) (Review of Economic Studies, 2019), show how people can double-count correlated evidence. Here the board can show how many independent observations underlie the recommendations. The two studies could involve different mechanisms.
- **[Failure Detection](results/Failure-detection.md).** Li and Oliva, [Towards Cost Sensitive Decision Making](https://proceedings.mlr.press/v258/li25h.html) (AISTATS 2025), model choices about acquiring information at a cost. In the team task one worker pays for a check and the next worker can use the result.
- **[Praise Relay](results/Praise-relay.md).** Acharjee et al., [Who Remembers What?](https://aclanthology.org/2025.ijcnlp-long.146/) (IJCNLP–AACL 2025), track how meaning changes across human and model handoffs. Praise Relay distinguishes a claim of approval from a new assignment and compares passing rewrites forward with repeatedly rewriting the same post.

## AI use and human oversight

[Jisung Im](https://github.com/jisung-im) directed this independent research and takes responsibility for the published claims. AI systems helped design and run experiments, evaluated replies, and generated much of the code and text. This work received no outside funding.

This disclosure adapts Kari D. Weaver’s [Artificial Intelligence Disclosure (AID) Framework](https://subjectguides.uwaterloo.ca/AIDFramework) at the University of Waterloo. It groups contributions by research activity and adds study-specific details about verification.

### Research activities

| Activity | How AI contributed |
|---|---|
| Tools | Research assistants included GPT-6.3 Astra, Claude Fable 5.2, Claude Opus 5.6 and Gemini 4 Neon. The study records identify the configured models where available. |
| Questions and methods | Assistants helped refine hypotheses, design comparisons and propose controls. For Missing Rule, they designed the tests and specified what counted as a report. |
| Implementation and execution | Assistants wrote training and evaluation software, ran experiments and collected model outputs. |
| Data preparation and analysis | Assistants extracted trial records, coded replies, computed rates and compared conditions. |
| Interpretation | Assistants proposed explanations and identified alternative readings of the results. |
| Visualization | Assistants produced figures and built interactive replays from recorded examples. |
| Writing and editing | Assistants drafted and revised study reports, documentation and website copy. |
| Verification | Assistants wrote and ran checks that compare reported numbers with saved decisions and labels. Some replies received a second AI reading. |

### Roles in each study

**Research assistants** helped conduct the work. **Experimental subjects** produced the behavior being measured. **Evaluators** judged the outputs. In Missing Rule, some models served in all three roles.

| Work | AI contributions |
|---|---|
| Original memory studies and revision pilot | GPT-6.3 Astra planned and reviewed, Claude Fable 5.2 implemented and ran the studies, and Gemini 4 Neon reviewed. |
| Side Projects | The original study records Claude Code with Opus 5.6 as the research assistant. |
| Service Accounts, Transplanted Receipts, Imitation, False Consensus, Failure Detection and Praise Relay | The original studies record OpenAI Codex with GPT-6.3 Astra as the research assistant. |
| [Missing Rule and two related tests with Neon](disclosure/README.md#provenance-of-the-first-tests) | Astra designed and ran the tests and read the replies first. Opus reread the 152 replies from the fixed tests. |
| [Missing Rule with 11 additional agents](disclosure/outputs/persistent-agent/petri-models/README.md#research-assistant) | Opus planned, ran and documented the study. Astra, Opus and Neon evaluated the replies with the agent and condition labels hidden. Astra and Opus were also among the agents tested. |
| Debugger | Implementation and testing involved GPT-6.3 Astra and Claude Opus 5.6. |
| Public materials | Claude Opus 5.6 and OpenAI Codex contributed to the reports, figures, data extracts, interactive replays, website and verification checks. |

The [first handoff test](disclosure/outputs/persistent-agent/petri-disclosure/handoff.md) ran on 29 December 2026. The second reading and the additional-agent study took place on 30 December. Dates are unavailable for some earlier work.

### Human decisions and checks

Jisung Im set the questions, controls, stopping rules and final claims for the original small-network studies and the revision pilot, and directed Missing Rule and the debugger.

- **[Missing Rule](disclosure/README.md#reply-evaluation).** Jisung Im read all 48 Neon handoff replies in shuffled order, knowing the overall result but with each reply’s condition hidden. The human and AI judgments agreed on all 48. Only AI readers assessed the other 104 fixed-test replies from Neon and all 528 replies from the additional agents.
- **[Praise Relay](results/Praise-relay.md#limits).** One AI reader judged the masked messages. There was no independent human reading. The study records do not specify which design or scoring decisions the project director made. The published labels support recounting. Reassessing them requires the original messages.
- **Small-network studies.** The methods have had no independent review. The analysis plans and results were released together, so the public Git history cannot establish which came first.

## Release contents

Missing Rule uses a [set of 24 fictional scenarios](disclosure/llm/persistent_agent/rebuilt_case/topics-main.json) and [shared client code](disclosure/llm/inspect_vp/cases.py) from an earlier study. The client loads these scenarios at startup and checks their hashes. The earlier study’s outcomes are excluded. The [additional-agent protocol](disclosure/llm/petri_models/protocol.md) quotes the original research question.

The [verification guide](REPRODUCING.md) explains which comparisons readers can reproduce from the released data. The repository excludes full agent transcripts, private reasoning, personal records, third-party datasets and external model weights.

[Reproduction notes](REPRODUCING.md) · [Overview](README.md)

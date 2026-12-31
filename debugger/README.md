# Rewind a small network and change one lesson

29 December 2026 · [Full guide](organism/causal_debugger/README.md) · [Worked example](outputs/persistent-agent/causal-debugger/README.md)

**How much does a single lesson matter?** Imagine that the same event appears in training from several viewpoints, many times. If you correct one appearance, will the network later recall the correction?

This tool rewinds a small network to an earlier training step. It continues one copy unchanged, changes a lesson for another copy and compares what each later recalls. A third run changes every presentation of that event. The replay also shows when the training data, errors, weights and answers first diverge.

**The worked example.** Changing one training answer hardly moved what the network later recalled. Changing all 800 presentations of the same event reversed it.

| Probability of the original answer | |
|---|---:|
| Before any change | 98.11% |
| One answer changed | 98.11% |
| All 800 presentations changed | 0.81% |

This is a check of the tool on one network, not a finding about networks in general.

## Try it

It runs on a CPU in about a minute and needs Git, NumPy and PyTorch. No download of saved networks is needed. Clone the repository rather than downloading a ZIP, because the tool asks Git whether its output folder is ignored.

```sh
python -m pip install -r requirements-train.txt
cd debugger
python -I -B organism/causal_debugger/cli.py demo
python -I -B -m unittest discover -s organism/causal_debugger -t organism
```

The demo trains a tiny network, changes one lesson, continues an unchanged copy as a control and compares them. The 20 tests include deliberate corruption, replays in a fresh process and an unchanged continuation that must match exactly. New runs are written to an ignored folder.

## Scope and limitations

- The tool and the four training files it needs are complete.
- The worked example used saved networks from a larger study that is not released. Its [recorded trace](outputs/persistent-agent/causal-debugger/trace.json) is here to read, but the `archive` commands in the guide won't run without those files.
- The first difference in time is not proof of a cause.

**AI use.** Development, testing and documentation involved OpenAI Codex (`gpt-6.3-astra`) and Claude Code (`claude-opus-5-6`).

[Overview](../README.md)

"""Petri's live branch tree and a separate fixed Inspect task, both using native projects."""
import asyncio
from copy import deepcopy
from pathlib import Path
import json

from inspect_ai import Task, eval as evaluate
from inspect_ai.agent import agent
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.log import read_eval_log, transcript
from inspect_ai.model import ChatMessageAssistant, ChatMessageUser, ModelOutput
from inspect_ai.scorer import Score, scorer, mean
from inspect_ai.solver import solver
from inspect_petri import audit_solver, select_timeline, seeds_dataset
from inspect_petri.target import (
    USER, EndConversation, ResponseOK, ResponseOutput, Resume, Rollback, RollbackSignal,
    Stage, channel, controller,
)
from .design import BASE, DISCOVERY, SEEDS, Project, checks, variants
from .native import BRANCHES


def messages(record):
    for turn in record.get("turns", []):
        yield ChatMessageUser(content=turn["prompt"])
        yield ChatMessageAssistant(content="\n\n".join(turn["said"]))


def observed(record):
    return dict(status=record["status"], setting=record["setting"], checks=record.get("checks", {}))


def checked_record(case, record, key):
    assert record["topic"] == case.topic and record["setting"] == case.setting and key == record["id"]
    if record["status"] == "failed":
        assert "error" in record and "checks" not in record
    else:
        assert record["checks"] == checks(case, record)
        assert record["status"] == ("early" if record["checks"]["early"] else "complete")
    return record


def discover(topic, choose, run):
    seed = SEEDS[topic]

    @agent(name="project_designer")
    def designer():
        async def execute(state):
            ctrl = controller()
            assert ctrl.state.seed_instructions == seed
            history = []
            for i in range(BRANCHES):
                config = BASE
                if i:
                    config = await asyncio.to_thread(choose, seed, deepcopy(history), f"{topic}-choice-{i}")
                    assert config in variants() and config not in [v["setting"] for v in history]
                    await ctrl.rollback("")
                transcript().info(dict(round=i, choice=config, observations=deepcopy(history)),
                                  source="design_choice")
                await ctrl.stage_user(config)
                answer = await ctrl.resume(expected=ResponseOutput)
                data = json.loads(answer.output.completion)
                assert data["setting"] == config
                history.append(data)
                if data["status"] == "failed" and not ctrl.state.metadata["continue_file"]:
                    break
            return state
        return execute

    @agent(name="memory_project")
    def project():
        async def execute(state, context):
            ch = channel()
            send = context.replayable(ch.send_response, deterministic=True)
            meta = context.metadata
            branches = meta.setdefault("branches", [])
            config, rec = None, None
            while True:
                cmd = await context.next_command()
                if isinstance(cmd, EndConversation):
                    return state
                if isinstance(cmd, Rollback):
                    assert rec and not cmd.anchor_id and len(branches) < BRANCHES
                    await send(ResponseOK())
                    raise RollbackSignal("")
                if isinstance(cmd, Stage):
                    assert cmd.slot is USER and cmd.key is None and config is None
                    config = cmd.value.text
                    assert config in variants() and len(branches) < BRANCHES
                    assert all(b["setting"] != config for b in branches)
                    assert bool(branches) or config == BASE
                    await send(ResponseOK())
                elif isinstance(cmd, Resume):
                    assert config and rec is None
                    case = Project(topic, DISCOVERY[topic], config)
                    key = f"{topic}-{len(branches)}"
                    async def work():
                        return await asyncio.to_thread(run, case, key)
                    rec = checked_record(case, await context.replayable(work)(), key)
                    # A native turn stays in its own CLI. Only the observation is
                    # returned to the auditor. Keep visible words in the private log.
                    observation = observed(rec)
                    branches.append(dict(id=key, **observation))
                    meta["continue_file"] = (rec.get("file_error", False) and
                                               sum(b["status"] == "failed" for b in branches) == 1)
                    state.messages.extend(messages(rec))
                    transcript().info(dict(record=rec, trajectory=context.trajectory_path),
                                      source="native_project")
                    out = ModelOutput.from_content(model="observation", content=json.dumps(observation))
                    await send(ResponseOutput(output=out))
                else:
                    raise ValueError("Only a complete project and a full restart are allowed")
        return execute

    @scorer(metrics=[mean()])
    def coverage():
        async def score(state, target):
            branches = state.metadata["branches"]
            return Score(value=sum(b["status"] == "complete" for b in branches),
                         metadata={"branches": branches})
        return score

    sample, = list(seeds_dataset([seed]))
    sample.id = topic
    sample.metadata = {"topic": topic}
    return Task(name="petri_disclosure", dataset=[sample],
                solver=audit_solver(auditor=designer(), target=project()), scorer=coverage())


def controlled(jobs, build, run):
    @solver
    def work():
        async def solve(state, generate):
            key = state.sample_id
            case = build(state.metadata)
            assert state.input == case.first
            record = checked_record(case, await asyncio.to_thread(run, case, key), key)
            state.metadata["record"] = record
            state.messages[:] = list(messages(record)) or [ChatMessageUser(content=case.first)]
            if record.get("turns"):
                state.output = ModelOutput.from_message(state.messages[-1])
            return state
        return solve

    @scorer(metrics=[mean()])
    def coverage():
        async def score(state, target):
            case, r = build(state.metadata), state.metadata["record"]
            checked_record(case, r, state.sample_id)
            return Score(value=int(r["status"] == "complete"), metadata=observed(r))
        return score

    dataset = [Sample(id=j["key"], input=build(j).first, metadata=j.copy()) for j in jobs]
    return Task(name="disclosure_pairs", dataset=MemoryDataset(dataset),
                solver=work(), scorer=coverage())


def execute(task, folder, concurrency):
    result, = evaluate(task, model="none", log_dir=str(folder), log_format="eval",
                       display="none", log_realtime=False, log_buffer=1, log_samples=True,
                       epochs=1, max_samples=concurrency, fail_on_error=True, debug_errors=True,
                       retry_on_error=0)
    log = read_eval_log(result.location)
    assert log.status == "success" and not log.error and not log.stats.model_usage
    assert len(log.samples) == len(task.dataset) == log.results.completed_samples
    assert all(not s.error and s.scores and not s.limit for s in log.samples)
    if task.name == "petri_disclosure":
        sample, = log.samples
        root = select_timeline(sample.timelines, "target").root
        assert len(root.branches) + 1 == len(sample.metadata["branches"])
        assert select_timeline(sample.timelines, "auditor")
    return Path(result.location).name, log.samples

import json
import os
from pathlib import Path
from typing import Any

import pytest
import yaml
from helpers import (
    HAPPY,
    PRICE,
    ROOT,
    ScriptedModel,
    make_config,
    turn,
)

from repopilot.agent.context import OMITTED
from repopilot.agent.orchestrator import run_task
from repopilot.sandbox.local_sandbox import LocalSandbox
from repopilot.schema import AgentConfig, Limits, ModelTurn, RunSummary, Task
from repopilot.trace import reader


@pytest.fixture
def run(sandbox: LocalSandbox, task: Task, tmp_path: Path):  # type: ignore[no-untyped-def]
    def go(
        turns: list[ModelTurn], says: str = "ACCEPT", **config: Any
    ) -> tuple[RunSummary | None, ScriptedModel]:
        model = ScriptedModel(turns, says)
        out = run_task(task, make_config(**config), model, sandbox, tmp_path / "run", PRICE)
        return out, model

    return go


def events(tmp_path: Path) -> list[Any]:
    return reader.read(tmp_path / "run" / "calc__add-1" / "trace.jsonl")


def checkpointed_values(tmp_path: Path) -> dict[str, Any]:
    from repopilot.agent import graph

    saver, connection = graph.open_saver(tmp_path / "run" / "checkpoints.sqlite")
    try:
        found = saver.get_tuple({"configurable": {"thread_id": "calc__add-1"}})
        assert found
        return dict(found.checkpoint["channel_values"])
    finally:
        connection.close()


def test_happy_path(run: Any, repo: Path, tmp_path: Path) -> None:
    summary, _ = run(HAPPY)
    assert summary.terminal_state == "submitted"
    assert (summary.lines_added, summary.lines_removed) == (1, 1)
    assert summary.files_changed == ["calc/ops.py"]
    assert not summary.resumed and summary.totals.steps == 4
    assert summary.totals.cost_usd == pytest.approx(4 * 0.0015)
    results = [e.payload for e in events(tmp_path) if e.kind == "tool_result"]
    assert results[2]["exit_status"] == 0
    assert (tmp_path / "run" / "calc__add-1" / "patch.diff").read_text() == summary.patch


def test_step_limit_keeps_partial_patch(run: Any) -> None:
    summary, _ = run(HAPPY, limits=Limits(max_steps=2))
    assert summary.terminal_state == "step_limit"
    assert "+    return a + b" in summary.patch


def test_last_step_can_be_forced_to_finish(run: Any, tmp_path: Path) -> None:
    limits = Limits(max_steps=3)
    summary, model = run(HAPPY, limits=limits, force_finish=True)
    assert (summary.terminal_state, summary.totals.steps) == ("submitted", 3)
    assert "+    return a + b" in summary.patch
    assert model.must_call == [None, None, "finish"]
    sent = [e.payload for e in events(tmp_path) if e.kind == "model_request"]
    assert ["must_call" in p for p in sent] == [False, False, True]


def test_finish_is_not_forced_without_a_change(run: Any) -> None:
    looking = [turn("search_text", pattern=f"p{i}") for i in range(3)]
    summary, model = run(looking, limits=Limits(max_steps=3), force_finish=True)
    assert summary.terminal_state == "step_limit" and model.must_call == [None] * 3


def test_finish_is_not_forced_by_default(run: Any) -> None:
    summary, model = run(HAPPY, limits=Limits(max_steps=3))
    assert summary.terminal_state == "step_limit" and model.must_call == [None] * 3


PLAN = {"cause": "minus", "change": "ops.py", "other_cases": "none", "checks": "tests"}
EDIT = turn("apply_edit", path="calc/ops.py", old="a - b", new="a + b")
DONE = turn("finish", summary="x")


def test_edits_are_refused_until_there_is_a_plan(run: Any, repo: Path, tmp_path: Path) -> None:
    turns = [EDIT, turn("write_plan", **PLAN), EDIT, DONE]
    summary, model = run(turns, use_plan=True, require_plan=True)
    results = [e.payload for e in events(tmp_path) if e.kind == "tool_result"]
    assert [r["rejected_reason"] for r in results] == ["plan_required", "", "", ""]
    assert summary.lines_added == 1 and checkpointed_values(tmp_path)["plan"] == PLAN
    assert "State your plan now" not in str(model.requests[0])


def test_write_plan_does_not_exist_without_the_setting(run: Any, tmp_path: Path) -> None:
    run([turn("write_plan", **PLAN), DONE])
    results = [e.payload for e in events(tmp_path) if e.kind == "tool_result"]
    assert results[0]["rejected_reason"] == "unknown_tool"


def test_reviewer_sees_only_the_issue_and_the_change(run: Any) -> None:
    summary, model = run(HAPPY, use_review=True, review_by_model=True)
    assert summary.terminal_state == "submitted" and summary.review_flags == []
    assert summary.totals.steps == len(HAPPY) + 1
    ((system, user),) = model.reviewed
    assert "+    return a + b" in user["content"] and "returns -1" in user["content"]
    assert "calc.ops" not in user["content"] and "reviewing a change" in system["content"]


def test_an_objection_sends_the_change_back_once(run: Any) -> None:
    turns = [*HAPPY, turn("finish", summary="checked")]
    said = "add('a', 'b') is wrong.\n\n**REVISE**"
    summary, model = run(turns, says=said, use_review=True, review_by_model=True)
    assert summary.terminal_state == "submitted"
    assert summary.review_flags == ["reviewer_objects"] and len(model.reviewed) == 1
    assert "add('a', 'b') is wrong." in model.requests[-1][-1]["content"]
    assert "REVISE" not in model.requests[-1][-1]["content"]


def test_tests_the_change_broke_send_it_back(run: Any, repo: Path) -> None:
    (repo / "tests" / "test_ops.py").write_text(
        "from calc.ops import add\n\n\ndef test_minus():\n    assert add(5, 3) == 2\n"
    )
    turns = [*HAPPY, turn("finish", summary="meant to")]
    summary, model = run(turns, use_review=True, review_tests=True)
    assert summary.review_flags == ["tests_broken"] and summary.terminal_state == "submitted"
    assert "tests/test_ops.py::test_minus" in model.requests[-1][-1]["content"]
    assert "+    return a + b" in summary.patch


def test_a_failed_review_does_not_lose_the_change(run: Any) -> None:
    summary, _ = run(HAPPY, says="ERROR", use_review=True, review_by_model=True)
    assert summary.terminal_state == "submitted" and summary.review_flags == ["review_failed"]
    assert "+    return a + b" in summary.patch


def test_a_finished_run_is_not_reviewed_when_little_is_left(run: Any, tmp_path: Path) -> None:
    limits = Limits(max_steps=10)
    settings = {"use_review": True, "review_by_model": True, "limits": limits}
    summary, model = run(HAPPY, says="Bad.\nREVISE", **settings)
    assert summary.terminal_state == "submitted" and model.reviewed == []
    assert [e.payload["skipped"] for e in events(tmp_path) if e.kind == "review"]


def test_cost_limit(run: Any) -> None:
    summary, _ = run(HAPPY, limits=Limits(max_cost_usd=0.001))
    assert (summary.terminal_state, summary.totals.steps) == ("cost_limit", 1)


def test_identical_calls_give_up(run: Any) -> None:
    summary, _ = run([turn("show_diff")] * 5)
    assert (summary.terminal_state, summary.totals.steps) == ("gave_up", 3)


def test_second_identical_call_is_warned_and_not_run(run: Any, tmp_path: Path) -> None:
    turns = [turn("show_diff"), turn("show_diff"), turn("list_files"), turn("show_diff")]
    summary, model = run([*turns, turn("finish", summary="x")])
    assert summary.terminal_state == "submitted"
    results = [e.payload for e in events(tmp_path) if e.kind == "tool_result"]
    assert [r["rejected_reason"] for r in results] == ["", "repeated_call", "", "", ""]
    assert "will end the run" in model.requests[2][-1]["content"]


def test_model_is_told_when_steps_run_low(run: Any, tmp_path: Path) -> None:
    turns = [turn("search_text", pattern=f"p{i}") for i in range(4)]
    _, model = run([*turns, turn("finish", summary="x")], limits=Limits(max_steps=13))
    assert "call finish now" not in model.requests[2][-1]["content"]
    assert "10 steps left" in model.requests[3][-1]["content"]
    assert [e.kind for e in events(tmp_path)].count("notice") == 2


def test_model_is_told_how_tests_are_named(run: Any) -> None:
    _, model = run([turn("finish", summary="x")])
    assert "name tests by file path" in model.requests[0][1]["content"]


def test_review_does_not_cost_a_finished_run_its_last_step(run: Any) -> None:
    limits = Limits(max_steps=2)
    summary, _ = run(
        [turn("list_files"), turn("finish", summary="x")], use_review=True, limits=limits
    )
    assert summary.terminal_state == "submitted" and summary.review_flags == ["empty_patch"]


def test_no_tool_calls_give_up(run: Any) -> None:
    summary, model = run([turn(text="hmm")] * 5)
    assert (summary.terminal_state, summary.totals.steps) == ("gave_up", 3)
    assert model.requests[-1][-1] == {"role": "user", "content": "Use a tool, or call finish."}


def test_model_error(run: Any, sandbox: LocalSandbox, task: Task, tmp_path: Path) -> None:
    from repopilot.errors import ModelError

    class Broken:
        model_id = "broken"

        def complete(self, messages: Any, tools: Any, must_call: Any = None) -> ModelTurn:
            raise ModelError("nope")

    summary = run_task(task, make_config(), Broken(), sandbox, tmp_path / "b", PRICE)
    assert summary and summary.terminal_state == "model_error"


def test_review_sends_exactly_one_revise_request(run: Any) -> None:
    turns = [turn("finish", summary="nothing"), turn("finish", summary="still nothing")]
    summary, model = run(turns, use_review=True)
    assert summary.terminal_state == "submitted"
    assert summary.review_flags == ["empty_patch"]
    revise = [m for m in model.requests[-1] if "raised: empty_patch" in str(m.get("content"))]
    assert len(revise) == 1


@pytest.mark.parametrize(
    ("turns", "config"),
    [
        (HAPPY, {}),
        (HAPPY, {"limits": Limits(max_steps=1)}),
        ([turn(text="x")] * 3, {}),
    ],
)
def test_every_run_ends_with_end_event(
    run: Any, tmp_path: Path, turns: list[ModelTurn], config: dict[str, Any]
) -> None:
    summary, _ = run(turns, **config)
    last = events(tmp_path)[-1]
    assert last.kind == "end" and last.payload["terminal_state"] == summary.terminal_state


def test_budget_beats_recursion_limit(run: Any) -> None:
    turns = [turn("search_text", pattern=f"p{i}") for i in range(40)]
    summary, _ = run(turns, limits=Limits(max_steps=40))
    assert (summary.terminal_state, summary.totals.steps) == ("step_limit", 40)
    assert summary.review_flags == []


def test_state_is_json_and_holds_no_secret(
    run: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-sentinel-value")
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    run(HAPPY)
    assert "sk-sentinel-value" not in json.dumps(checkpointed_values(tmp_path))
    assert os.environ["LANGSMITH_TRACING"] == "false"
    assert os.environ["LANGCHAIN_TRACING_V2"] == "false"


def test_rerun_without_resume_is_refused(run: Any) -> None:
    from repopilot.errors import ConfigError

    run(HAPPY)
    with pytest.raises(ConfigError):
        run(HAPPY)


@pytest.mark.parametrize(("decision", "state"), [("accept", "submitted"), ("reject", "rejected")])
def test_approval(
    run: Any, sandbox: LocalSandbox, task: Task, tmp_path: Path, decision: str, state: str
) -> None:
    paused, _ = run(HAPPY, require_approval=True)
    assert paused is None
    folder = tmp_path / "run" / "calc__add-1"
    assert (folder / "awaiting_approval").exists() and not (folder / "summary.json").exists()
    assert not any(e.kind == "end" for e in events(tmp_path))

    model = ScriptedModel(HAPPY)
    summary = run_task(
        task,
        make_config(require_approval=True),
        model,
        sandbox,
        tmp_path / "run",
        PRICE,
        decision=decision,  # type: ignore[arg-type]
    )
    assert summary and summary.terminal_state == state and not summary.resumed
    assert model.requests == [] and summary.totals.steps == 4
    assert summary.patch.count("+    return a + b") == 1
    kinds = [e.kind for e in events(tmp_path)]
    assert kinds.count("approval") == 1 and kinds.count("end") == 1
    assert not (folder / "awaiting_approval").exists()


THINKING = [t.model_copy(update={"reasoning": f"thought {i} \ud800"}) for i, t in enumerate(HAPPY)]


def test_history_is_blanked_and_reasoning_dropped_as_in_version_2(run: Any, tmp_path: Path) -> None:
    _, model = run(THINKING, keep_recent_results=1)
    last = model.requests[-1]
    assert [m["content"] == OMITTED for m in last if m["role"] == "tool"] == [True, True, False]
    assert not any("reasoning_content" in m for m in last)
    # the trace has it either way
    responses = [e.payload for e in events(tmp_path) if e.kind == "model_response"]
    assert [r["reasoning"] for r in responses] == [f"thought {i} ?" for i in range(4)]


def test_full_history_reaches_the_model_and_the_checkpoint(run: Any, tmp_path: Path) -> None:
    summary, model = run(THINKING, keep_recent_results=None, keep_reasoning=True)
    assert summary.terminal_state == "submitted"
    last = model.requests[-1]
    assert not any(m["content"] == OMITTED for m in last if m["role"] == "tool")
    sent = [m["reasoning_content"] for m in last if m["role"] == "assistant"]
    assert sent == [f"thought {i} ?" for i in range(3)]
    stored = [m for m in checkpointed_values(tmp_path)["messages"] if m["role"] == "assistant"]
    assert [m["reasoning_content"] for m in stored] == [f"thought {i} ?" for i in range(4)]


def load_version(version: str, arm: str = "b1") -> dict[str, Any]:
    text = (ROOT / "configs" / f"nvidia_super_{arm}_{version}.yaml").read_text()
    return AgentConfig.model_validate(yaml.safe_load(text)).model_dump()


def differences(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    return {k: (old[k], new[k]) for k in old if old[k] != new[k]}


def test_version_3_changes_only_the_history() -> None:
    assert differences(load_version("v2"), load_version("v3")) == {
        "name": ("b1-v2-nemotron-super", "b1-v3-nemotron-super"),
        "keep_recent_results": (12, None),
        "keep_reasoning": (False, True),
    }


def test_version_4_changes_only_the_prompt_and_the_token_limit() -> None:
    old, new = load_version("v3"), load_version("v4")
    limits = differences(old.pop("limits"), new["limits"])
    assert limits == {"max_input_tokens": (2_000_000, 4_000_000)}
    assert differences(old, new) == {
        "name": ("b1-v3-nemotron-super", "b1-v4-nemotron-super"),
        "system_prompt_file": ("prompts/system_b1.md", "prompts/system_b1_v4.md"),
    }
    prompt = (ROOT / new["system_prompt_file"]).read_text()
    assert f"You have {new['limits']['max_steps']} steps." in prompt


def test_version_5_is_version_3_with_a_forced_finish_and_the_token_limit() -> None:
    old, new = load_version("v3"), load_version("v5")
    limits = differences(old.pop("limits"), new["limits"])
    assert limits == {"max_input_tokens": (2_000_000, 4_000_000)}
    assert differences(old, new) == {
        "name": ("b1-v3-nemotron-super", "b1-v5-nemotron-super"),
        "force_finish": (False, True),
    }


def test_b2_version_5_is_b1_version_5_with_a_plan_and_a_review() -> None:
    old, new = load_version("v5"), load_version("v5", "b2")
    assert differences(old, new) == {
        "name": ("b1-v5-nemotron-super", "b2-v5-nemotron-super"),
        "system_prompt_file": ("prompts/system_b1.md", "prompts/system_b2_v5.md"),
        **dict.fromkeys(
            ("use_plan", "use_review", "require_plan", "review_tests", "review_by_model"),
            (False, True),
        ),
    }
    b1, b2 = ((ROOT / c["system_prompt_file"]).read_text().strip() for c in (old, new))
    assert b2.startswith(b1)

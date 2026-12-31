"""B0-E (decision 27). Needs mini-swe-agent, which is not a dependency of this package:

uv run --with mini-swe-agent==3.1.0 pytest tests/test_b0_same_ending.py
"""

import importlib.util
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("minisweagent")

from minisweagent.environments.local import LocalEnvironment  # noqa: E402
from minisweagent.exceptions import FormatError, Submitted  # noqa: E402

from repopilot.agent.budget import LAST_SECONDS, LAST_STEPS, NOTICE_SECONDS, NOTICE_STEPS  # noqa: E402
from repopilot.scoring.baseline import load_baseline  # noqa: E402

SCRIPT = Path(__file__).parents[1] / "scripts" / "b0_same_ending.py"
spec = importlib.util.spec_from_file_location("b0e", SCRIPT)
b0e = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b0e)

SUBMIT = "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt"


class Env(LocalEnvironment):
    """The local shell in place of a container."""

    container_id = "x"

    def _check_finished(self, output):
        first, _, rest = output["output"].lstrip().partition("\n")
        if first.strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" and not output["returncode"]:
            raise Submitted(
                {
                    "role": "exit",
                    "content": rest,
                    "extra": {"exit_status": "Submitted", "submission": rest},
                }
            )


class Model:
    """Plays a list of commands, then repeats `true`. A None is a reply without a tool call."""

    def __init__(self, commands):
        self.commands = list(commands)
        self.seen = []
        self.config = SimpleNamespace(model_name="fake")

    def query(self, messages, **_):
        self.seen.append([dict(m) for m in messages])
        command = self.commands.pop(0) if self.commands else "true"
        if command is None:
            raise FormatError({"role": "user", "content": "no tool call", "extra": {}})
        usage = {"prompt_tokens": 1, "completion_tokens": 1}
        extra = {"actions": [{"command": command}], "cost": 0.0, "response": {"usage": usage}}
        return {"role": "assistant", "content": "", "extra": extra}

    def format_message(self, **kwargs):
        return kwargs

    def format_observation_messages(self, message, outputs, template_vars=None):
        return [{"role": "tool", "content": o["output"], "extra": {}} for o in outputs]

    def get_template_vars(self, **_):
        return {}

    def serialize(self):
        return {}


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "testbed"
    (root / "pkg" / "tests").mkdir(parents=True)
    (root / "pkg" / "a.py").write_bytes(b"x = 1\ny = 2")  # no newline at the end
    (root / "pkg" / "latin.txt").write_bytes(b"caf\xe9\n")
    (root / "pkg" / "tests" / "test_a.py").write_text("def test(): pass\n")
    git(tmp_path, "init", "-q", str(root))
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "start")
    (root / "built.py").write_text("made = 'by the image'\n")  # untracked before the run

    def local(env, argv):
        done = subprocess.run(argv, cwd=root, capture_output=True)
        if done.returncode:
            raise b0e.CollectError(done.stderr.decode())
        return done.stdout

    monkeypatch.setattr(b0e, "in_container", local)
    return root


def agent(repo, commands, steps=60, seconds=1800):
    progress = SimpleNamespace(update_instance_status=lambda *a: None)
    return b0e.SameEndingAgent(
        Model(commands),
        Env(cwd=str(repo)),
        progress_manager=progress,
        instance_id="a__b-1",
        system_template="s",
        instance_template="{{task}}",
        step_limit=steps,
        cost_limit=1.0,
        wall_time_limit_seconds=seconds,
        context={"context_class": "full"},
    )


def applies(repo, patch):
    """The patch turns a clean checkout into the changed files."""
    git(repo, "stash", "-qu")
    done = subprocess.run(["git", "apply", "-"], cwd=repo, input=patch.encode())
    return done.returncode == 0


def notes(run):
    return [m["content"] for m in run.messages if "left. " in str(m.get("content"))]


def test_the_warning_points_are_those_of_b1():
    ours = (b0e.NOTICE_STEPS, b0e.NOTICE_SECONDS, b0e.LAST_STEPS, b0e.LAST_SECONDS)
    assert ours == (NOTICE_STEPS, NOTICE_SECONDS, LAST_STEPS, LAST_SECONDS)


@pytest.mark.parametrize(
    ("steps", "seconds", "start", "advice"),
    [
        (11, 301, "", ""),
        (10, 900, "[about 10 steps left.", b0e.SUBMIT_NOW),
        (4, 900, "[about 4 steps left.", b0e.SUBMIT_NOW),
        (3, 900, "[about 3 steps left.", b0e.SUBMIT_NEXT),
        (40, 300, "[about 5 minutes left.", b0e.SUBMIT_NOW),
        (40, 120, "[about 2 minutes left.", b0e.SUBMIT_NEXT),
        (5, -4, "[about 5 steps and 0 minutes left.", b0e.SUBMIT_NEXT),
    ],
)
def test_notice(steps, seconds, start, advice):
    text = b0e.notice(steps, seconds)
    assert text.startswith(start) and advice in text and bool(text) == bool(start)


def test_first_warning_follows_step_50_and_reaches_the_model(repo):
    run = agent(repo, [])
    assert run.run("t")["exit_status"] == "LimitsExceeded"
    seen = run.model.seen
    assert len(seen) == 60
    assert not any("left. " in m["content"] for m in seen[49])
    assert "[about 10 steps left." in seen[50][-1]["content"]
    assert "[about 1 steps left." in seen[59][-1]["content"]


def test_a_change_is_submitted_after_step_60(repo):
    run = agent(repo, ["printf 'x = 5\\ny = 2' > pkg/a.py"], steps=4)
    out = run.run("t")
    assert (out["exit_status"], out["forced"], run.n_calls) == ("Submitted", True, 4)
    assert run.ending["forced"]
    assert "-x = 1\n+x = 5\n" in out["submission"]
    assert out["submission"].endswith("\\ No newline at end of file\n")
    assert applies(repo, out["submission"])
    assert (repo / "pkg" / "a.py").read_bytes() == b"x = 5\ny = 2"


def test_work_done_on_the_last_step_counts(repo):
    out = agent(repo, ["true", "echo z >> pkg/a.py"], steps=2).run("t")
    assert "z" in out["submission"]


def test_no_change_is_not_forced(repo):
    run = agent(repo, ["echo 1 > scratch.py", "echo 2 > pkg/tests/test_new.py"], steps=3)
    out = run.run("t")
    assert (out["exit_status"], out["submission"]) == ("LimitsExceeded", "")
    assert not run.ending["forced"]


def test_time_does_not_force(repo):
    run = agent(repo, ["echo z >> pkg/a.py", "sleep 1.2"], seconds=1)
    out = run.run("t")
    assert (out["exit_status"], out["submission"]) == ("TimeExceeded", "")


def test_own_submission_is_left_alone(repo):
    run = agent(
        repo,
        ["echo z >> pkg/a.py", "echo 1 > pkg/new.py", "git diff > patch.txt", SUBMIT],
        steps=4,
    )
    out = run.run("t")
    assert out["exit_status"] == "Submitted" and "forced" not in out
    assert "pkg/a.py" in out["submission"] and "new.py" not in out["submission"]
    assert not run.ending["forced"]


def test_commits_staging_and_stashes_do_not_hide_or_invent_changes(repo):
    out = agent(repo, ["echo z >> pkg/a.py && git commit -qam work"], steps=2).run("t")
    assert "+y = 2z" in out["submission"]
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    stashed = agent(repo, ["echo z >> pkg/a.py && git stash -q"], steps=2).run("t")
    assert stashed["exit_status"] == "LimitsExceeded"


def test_what_is_collected(repo):
    commands = [
        "echo 'n = 1' > 'pkg/new file.py'",
        "echo 1 > pkg/notes.md; echo 1 > repro.py; echo 1 > patch.txt",
        "echo 1 >> pkg/tests/test_a.py; echo 'more = 1' >> built.py; rm pkg/a.py",
    ]
    patch = agent(repo, commands, steps=3).run("t")["submission"]
    files = {line.split(" b/")[-1] for line in patch.splitlines() if line.startswith("diff --git")}
    assert files == {"pkg/new file.py", "built.py", "pkg/a.py"}


def test_other_encodings_survive(repo):
    out = agent(repo, ["printf 'th\\351\\n' >> pkg/latin.txt"], steps=1).run("t")
    json.dumps(out["submission"])
    assert applies(repo, out["submission"])
    assert (repo / "pkg" / "latin.txt").read_bytes() == b"caf\xe9\nth\xe9\n"


def test_the_models_index_is_untouched(repo):
    before = git(repo, "status", "--porcelain")
    run = agent(repo, [])
    b0e.collect(run.env, run.base)
    assert git(repo, "status", "--porcelain") == before


def test_a_reply_without_a_command_on_the_last_step_is_still_forced(repo):
    out = agent(repo, ["echo z >> pkg/a.py", None], steps=2).run("t")
    assert out["forced"]


def test_a_broken_repository_submits_nothing(repo):
    run = agent(repo, ["echo z >> pkg/a.py; mv .git gone"], steps=1)
    assert run.run("t")["exit_status"] == "LimitsExceeded"
    assert run.ending["collect_error"]


def test_a_collection_that_fails_once_is_tried_again(repo, monkeypatch):
    run = agent(repo, ["echo z >> pkg/a.py"], steps=1)
    real, calls = b0e.collect, []

    def slow_once(env, base):
        calls.append(1)
        if len(calls) == 1:
            raise b0e.CollectError("timed out")
        return real(env, base)

    monkeypatch.setattr(b0e, "collect", slow_once)
    assert run.run("t")["forced"] and len(calls) == 2
    assert "collect_error" not in run.ending


def test_a_dead_container_stops_the_run(repo, monkeypatch):
    run = agent(repo, ["echo z >> pkg/a.py"], steps=1)

    def dead(env, argv):
        raise b0e.CollectError("No such container")

    monkeypatch.setattr(b0e, "in_container", dead)
    with pytest.raises(b0e.CollectError):
        run.run("t")


def test_a_forced_run_is_imported_as_submitted(repo, tmp_path):
    run = agent(repo, ["echo z >> pkg/a.py"], steps=3)
    patch = run.run("t")["submission"]
    folder = tmp_path / "raw" / "a__b-1"
    data = run.save(folder / "a__b-1.traj.json", {"instance_id": "a__b-1"})
    pred = {"model_name_or_path": "fake", "instance_id": "a__b-1", "model_patch": patch}
    (tmp_path / "raw" / "preds.json").write_text(json.dumps({"a__b-1": pred}))
    [summary] = load_baseline(tmp_path / "raw")
    assert (summary.terminal_state, summary.patch) == ("submitted", patch)
    assert data["info"]["ending"] == {"warnings": 3, "forced": True}


def test_the_batch_runner_uses_this_agent(monkeypatch):
    monkeypatch.setattr(b0e.swebench, "app", lambda: None)
    monkeypatch.setattr(b0e.swebench, "ProgressTrackingAgent", object)
    b0e.main()
    assert b0e.swebench.ProgressTrackingAgent is b0e.SameEndingAgent

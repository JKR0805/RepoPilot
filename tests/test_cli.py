import json
from pathlib import Path

import pytest
from helpers import HAPPY, PRICE, ROOT, ScriptedModel
from typer.testing import CliRunner

from repopilot import cli
from repopilot.errors import ConfigError
from repopilot.schema import Task
from repopilot.tasks.sample import write_instances

runner = CliRunner()


def config_file(tmp_path: Path, model_id: str) -> Path:
    prices = tmp_path / "prices.yaml"
    prices.write_text(json.dumps({"models": {model_id: PRICE.model_dump()}}))
    text = (ROOT / "configs" / "b1_tools.yaml").read_text()
    text = text.replace('"<provider/model>"', f'"{model_id}"')
    text = text.replace("configs/prices.yaml", prices.as_posix())
    text = text.replace("prompts/", (ROOT / "prompts").as_posix() + "/")
    path = tmp_path / "config.yaml"
    path.write_text(text)
    return path


def custom_setup(tmp_path: Path, task: Task) -> Path:
    folder = tmp_path / "custom_tasks"
    folder.mkdir()
    item = {
        "instance_id": task.instance_id,
        "repo_path": task.workdir,
        "base_commit": task.base_commit,
        "problem_statement": task.problem_statement,
        "test_command": task.test_command,
    }
    (folder / "a.yaml").write_text(json.dumps(item))
    listed = tmp_path / "list.txt"
    write_instances(listed, [task.instance_id], {"dataset": "custom"})
    return listed


def test_run_summary_compare(tmp_path: Path, task: Task, monkeypatch: pytest.MonkeyPatch) -> None:
    listed = custom_setup(tmp_path, task)
    config = config_file(tmp_path, "scripted/model")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli, "make_model", lambda config: ScriptedModel(HAPPY))
    argv = ["run", "--config", str(config), "--instances", str(listed), "--out", "runs/a"]

    refused = runner.invoke(cli.app, argv)
    assert isinstance(refused.exception, ConfigError)

    monkeypatch.setenv("REPOPILOT_ALLOW_LOCAL", "1")
    done = runner.invoke(cli.app, argv)
    assert done.exit_code == 0, done.output
    assert "submitted steps=4" in done.output
    assert "already done" in runner.invoke(cli.app, argv).output
    manifest = json.loads((tmp_path / "runs" / "a" / "manifest.json").read_text())
    assert manifest["langgraph_version"] == "1.3.6" and len(manifest["tool_schema_hash"]) == 64

    table = runner.invoke(cli.app, ["summary", "runs/a"])
    assert "b1-tools" in table.output
    unscored = runner.invoke(cli.app, ["compare", "runs/a", "runs/a"])
    assert isinstance(unscored.exception, ConfigError)


def test_placeholder_model_is_refused() -> None:
    from repopilot.settings import load_config

    with pytest.raises(ConfigError):
        cli.make_model(load_config(ROOT / "configs" / "b2_plan_review.yaml"))

"""Command-line interface."""

import hashlib
import json
from pathlib import Path
from typing import Annotated

import typer

from repopilot.settings import disable_langsmith

disable_langsmith()

from repopilot.agent.budget import load_price  # noqa: E402
from repopilot.agent.model import LiteLLMModel, Model  # noqa: E402
from repopilot.agent.orchestrator import (  # noqa: E402
    AWAITING,
    Decision,
    instance_dir,
    run_task,
    write_summary,
)
from repopilot.analysis.compare import mcnemar, resolved_rate  # noqa: E402
from repopilot.analysis.summary import load_summaries, write_report  # noqa: E402
from repopilot.errors import ConfigError, RepoPilotError, SandboxError  # noqa: E402
from repopilot.manifest import build_manifest  # noqa: E402
from repopilot.sandbox.base import Sandbox  # noqa: E402
from repopilot.sandbox.docker_sandbox import DockerSandbox  # noqa: E402
from repopilot.sandbox.local_sandbox import LocalSandbox  # noqa: E402
from repopilot.schema import AgentConfig, Manifest, RunSummary, Task, Totals  # noqa: E402
from repopilot.scoring import predictions, results, run_harness  # noqa: E402
from repopilot.scoring.baseline import load_baseline  # noqa: E402
from repopilot.scoring.sanity import run_sanity  # noqa: E402
from repopilot.settings import load_config, local_sandbox_allowed  # noqa: E402
from repopilot.tasks import custom, swebench  # noqa: E402
from repopilot.tasks.sample import (  # noqa: E402
    InstanceList,
    read_instances,
    stratified_sample,
    write_instances,
)

app = typer.Typer(add_completion=False, no_args_is_help=True)

CUSTOM = "custom"


def make_model(config: AgentConfig) -> Model:
    if "<" in config.model_id:
        raise ConfigError("set model_id in the config; it is still the placeholder")
    return LiteLLMModel(config.model_id)


def make_sandbox(task: Task, config: AgentConfig, run_dir: Path, reuse: bool) -> Sandbox:
    if task.image_ref == "local":
        if not local_sandbox_allowed():
            raise ConfigError("local repositories are not sandboxed; set REPOPILOT_ALLOW_LOCAL=1")
        return LocalSandbox(Path(task.workdir))
    run_key = hashlib.sha256(str(run_dir.resolve()).encode()).hexdigest()[:10]
    name = f"repopilot-{run_key}-{task.instance_id}"
    return DockerSandbox.start(
        task.image_ref, config.limits, name=name, workdir=task.workdir, reuse=reuse
    )


def load_task_list(instances: InstanceList) -> list[Task]:
    dataset = instances.require("dataset")
    if dataset == CUSTOM:
        by_id = {t.instance_id: t for t in custom.load_custom(Path("custom_tasks"))}
        missing = [i for i in instances.ids if i not in by_id]
        if missing:
            raise ConfigError(f"unknown custom tasks: {', '.join(missing)}")
        return [by_id[i] for i in instances.ids]
    return swebench.load_tasks(
        dataset, instances.require("split"), instances.require("revision"), instances.ids
    )


def _manifest(run_dir: Path) -> Manifest:
    path = run_dir / "manifest.json"
    if not path.exists():
        raise ConfigError(f"{run_dir} is not a run directory (no manifest.json)")
    return Manifest.model_validate_json(path.read_text(encoding="utf-8"))


def _write_manifest(run_dir: Path, manifest: Manifest) -> None:
    """A run directory belongs to one experiment; refuse to mix settings into it."""
    path = run_dir / "manifest.json"
    if path.exists():
        old = _manifest(run_dir)
        fields = ["config", "instances_sha256", "prompt_hashes", "tool_schema_hash", "prices"]
        changed = [f for f in fields if getattr(old, f) != getattr(manifest, f)]
        if changed:
            raise ConfigError(f"{run_dir} was made with different {', '.join(changed)}")
        return
    run_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")


def _failed(task: Task, config: AgentConfig, resumed: bool) -> RunSummary:
    return RunSummary(
        instance_id=task.instance_id,
        config_name=config.name,
        model_id=config.model_id,
        terminal_state="sandbox_error",
        patch="",
        files_changed=[],
        lines_added=0,
        lines_removed=0,
        test_files_touched=[],
        review_flags=[],
        totals=Totals(),
        resumed=resumed,
    )


@app.command()
def sample(
    dataset: Annotated[str, typer.Option()],
    revision: Annotated[str, typer.Option(help="Dataset commit SHA")],
    n: Annotated[int, typer.Option()],
    seed: Annotated[int, typer.Option()],
    out: Annotated[Path, typer.Option()],
    split: Annotated[str, typer.Option()] = "test",
) -> None:
    """Create a seeded, difficulty-stratified instance list."""
    rows = swebench.load_rows(dataset, split, revision)
    ids = stratified_sample(rows, n, seed)
    meta = {"dataset": dataset, "split": split, "revision": revision, "seed": str(seed)}
    digest = write_instances(out, ids, meta)
    typer.echo(f"{len(ids)} instances -> {out}\nsha256 {digest}")


@app.command()
def run(
    config: Annotated[Path, typer.Option()],
    instances: Annotated[Path, typer.Option()],
    out: Annotated[Path, typer.Option()],
    resume: Annotated[bool, typer.Option("--resume")] = False,
    max_total_cost: Annotated[float | None, typer.Option(help="USD cap for the run")] = None,
) -> None:
    """Run the agent over an instance list."""
    agent_config = load_config(config)
    price = load_price(Path(agent_config.prices_file), agent_config.model_id)
    model = make_model(agent_config)
    listed = read_instances(instances)
    tasks = load_task_list(listed)
    _write_manifest(out, build_manifest(agent_config, price, listed, instances))
    for task in tasks:
        folder = instance_dir(out, task.instance_id)
        if (folder / "summary.json").exists():
            typer.echo(f"{task.instance_id}: already done")
            continue
        if (folder / AWAITING).exists():
            typer.echo(f"{task.instance_id}: awaiting_approval")
            continue
        spent = sum(s.totals.cost_usd for s in load_summaries(out))
        if max_total_cost is not None and spent >= max_total_cost:
            typer.echo(f"experiment cost cap reached (${spent:.4f}); stopping")
            break
        try:
            interrupted = resume and (folder / "trace.jsonl").exists()
            sandbox = make_sandbox(task, agent_config, out, reuse=interrupted)
        except SandboxError as exc:
            typer.echo(f"{task.instance_id}: sandbox_error: {exc}")
            # with --resume, leave an interrupted run resumable instead of closing it
            if not resume:
                write_summary(out, _failed(task, agent_config, resumed=False))
            continue
        try:
            summary = run_task(task, agent_config, model, sandbox, out, price, resume=resume)
        finally:
            sandbox.close()
        if summary is None:
            typer.echo(f"{task.instance_id}: awaiting_approval")
        else:
            typer.echo(
                f"{task.instance_id}: {summary.terminal_state} "
                f"steps={summary.totals.steps} cost=${summary.totals.cost_usd:.4f}"
            )


@app.command()
def approve(
    run_dir: Annotated[Path, typer.Option("--run")],
    instance: Annotated[str, typer.Option()],
    decision: Annotated[str, typer.Option(help="accept or reject")],
) -> None:
    """Resume a run paused at the approval node."""
    choices: dict[str, Decision] = {"accept": "accept", "reject": "reject"}
    if decision not in choices:
        raise ConfigError("decision must be accept or reject")
    if not (instance_dir(run_dir, instance) / AWAITING).exists():
        raise ConfigError(f"{instance} is not awaiting approval")
    manifest = _manifest(run_dir)
    listed = read_instances(Path(manifest.instances_file))
    if listed.sha256 != manifest.instances_sha256:
        raise ConfigError("the instance list changed since the run")
    task = next(t for t in load_task_list(listed) if t.instance_id == instance)
    config = manifest.config
    price = load_price(Path(config.prices_file), config.model_id)
    sandbox = make_sandbox(task, config, run_dir, reuse=True)
    try:
        summary = run_task(
            task, config, make_model(config), sandbox, run_dir, price, decision=choices[decision]
        )
    finally:
        sandbox.close()
    typer.echo(f"{instance}: {summary.terminal_state if summary else 'still paused'}")


@app.command()
def score(
    run_dir: Annotated[Path, typer.Option("--run")],
    dataset: Annotated[str, typer.Option()],
    split: Annotated[str, typer.Option()] = "test",
    max_workers: Annotated[int, typer.Option()] = 2,
    modal: Annotated[bool, typer.Option("--modal")] = False,
) -> None:
    """Score a run's patches with the official harness."""
    summaries = load_summaries(run_dir)
    if not summaries:
        raise ConfigError(f"no summaries in {run_dir}")
    name = summaries[0].config_name
    path = run_dir / "predictions.jsonl"
    predictions.write_predictions(summaries, name, path)
    report = run_harness.run_evaluation(
        dataset,
        str(path),
        run_harness.unique_run_id(run_dir.resolve().name),
        [s.instance_id for s in summaries],
        max_workers,
        model_name=name,
        work_dir=run_dir / "harness",
        split=split,
        modal=modal,
    )
    scored = results.attach(summaries, results.read_report(report))
    for summary in scored:
        write_summary(run_dir, summary)
    unscored = [s.instance_id for s in scored if s.resolved is None]
    typer.echo(f"resolved {sum(s.resolved is True for s in scored)}/{len(scored)}")
    if unscored:
        typer.echo(f"harness could not evaluate: {', '.join(unscored)}")


@app.command()
def import_baseline(
    source: Annotated[Path, typer.Option("--from", help="mini-swe-agent output directory")],
    out: Annotated[Path, typer.Option()],
) -> None:
    """Turn a mini-swe-agent run into a run directory that `score` and `compare` accept."""
    summaries = load_baseline(source)
    for item in summaries:
        write_summary(out, item)
    typer.echo(f"imported {len(summaries)} instances into {out}")


@app.command()
def sanity(
    instances: Annotated[Path, typer.Option()],
    dataset: Annotated[str, typer.Option()],
    split: Annotated[str, typer.Option()] = "test",
    out: Annotated[Path, typer.Option()] = Path("runs/sanity"),
    max_workers: Annotated[int, typer.Option()] = 2,
    modal: Annotated[bool, typer.Option("--modal")] = False,
) -> None:
    """Score gold patches (all must resolve) and empty patches (none may)."""
    ids = read_instances(instances).ids
    result = run_sanity(dataset, split, ids, out, max_workers, modal)
    typer.echo(json.dumps({"ok": result.ok, **result.__dict__}, indent=2))
    if not result.ok:
        raise typer.Exit(1)


@app.command()
def compare(run_a: Path, run_b: Path) -> None:
    """Paired comparison of two scored runs."""
    sides = []
    for folder in (run_a, run_b):
        rows = {s.instance_id: s.resolved for s in load_summaries(folder) if s.resolved is not None}
        if not rows:
            raise ConfigError(f"no scored runs in {folder}")
        sides.append(rows)
    a, b = sides
    shared = sorted(a.keys() & b.keys())
    for label, rows in (("A", a), ("B", b)):
        p, low, high = resolved_rate([rows[i] for i in shared])
        typer.echo(f"{label}: {p:.1%} ({low:.1%} to {high:.1%}) on {len(shared)} shared")
    test = mcnemar(a, b)
    typer.echo(
        f"McNemar: only A resolved {test['b10']}, "
        f"only B resolved {test['b01']}, p = {test['p']:.3f}"
    )


@app.command()
def summary(run_dir: Path) -> None:
    """Write the CSV and Markdown tables for a run."""
    typer.echo(write_report(run_dir))


def main() -> None:
    try:
        app()
    except RepoPilotError as exc:
        typer.echo(f"error: {exc}", err=True)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()

"""Replay saved baseline runs without a model and collect the change each one left (decision 27).

    ~/.venvs/mini/bin/python scripts/replay_b0.py --raw runs/v100/b0-raw --out runs/replay

Takes every run that hit the step limit, and ten submitted runs drawn with a fixed seed as a check
of the method. Writes the collected changes as a mini-swe-agent output folder, which `repopilot
import-baseline` and `score` accept, and `replay.jsonl` with what differed. Finished tasks are
skipped.
"""

import argparse
import json
import random
import subprocess
import time
from pathlib import Path
from typing import Any

from b0_same_ending import CollectError, collect, snapshot
from minisweagent.environments.docker import DockerEnvironment
from minisweagent.exceptions import Submitted

SEED, CHECKS = 20261231, 10


def choose(raw: Path) -> list[tuple[str, str]]:
    ends = {}
    for path in raw.glob("*/*/*.traj.json"):
        ends[path.parent.name] = json.loads(path.read_text(encoding="utf-8"))["info"]["exit_status"]
    limited = sorted(i for i, end in ends.items() if end == "LimitsExceeded")
    submitted = sorted(i for i, end in ends.items() if end == "Submitted")
    drawn = sorted(random.Random(SEED).sample(submitted, CHECKS))
    return [(i, "limited") for i in limited] + [(i, "check") for i in drawn]


def replay(trajectory: dict[str, Any]) -> dict[str, Any]:
    """Run the saved commands in order in a fresh container."""
    config = dict(trajectory["info"]["config"]["environment"])
    env = DockerEnvironment(**config)
    differ, submission, count = [], None, 0
    try:
        base = snapshot(env)
        saved = [m["extra"] for m in trajectory["messages"] if m.get("role") == "tool"]
        actions = [
            action
            for message in trajectory["messages"]
            for action in (message.get("extra") or {}).get("actions") or []
        ]
        for n, action in enumerate(actions):
            count += 1
            try:
                got = env.execute(action)["returncode"]
            except Submitted as done:
                submission = done.messages[0]["extra"]["submission"]
                break
            want = saved[n]["returncode"] if n < len(saved) else None
            if got != want:
                differ.append({"n": n, "was": want, "now": got, "command": action["command"][:200]})
        try:
            patch, error = collect(env, base), ""
        except CollectError as exc:
            patch, error = "", str(exc)
    finally:
        subprocess.run(["docker", "rm", "-f", env.container_id], capture_output=True)
        env.container_id = None
    return {
        "commands": count,
        "of": len(actions),
        "exit_codes_differ": differ,
        "submission": submission,
        "patch": patch,
        "collect_error": error,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", nargs="*", help="these tasks only")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    log = args.out / "replay.jsonl"
    done = {json.loads(x)["id"] for x in log.read_text().splitlines()} if log.exists() else set()
    for task, kind in choose(args.raw):
        if task in done or (args.only and task not in args.only):
            continue
        [path] = args.raw.glob(f"*/{task}/{task}.traj.json")
        trajectory = json.loads(path.read_text(encoding="utf-8"))
        image = trajectory["info"]["config"]["environment"]["image"]
        had = subprocess.run(["docker", "image", "inspect", image], capture_output=True)
        if had.returncode:
            subprocess.run(["docker", "pull", "-q", image], check=True, capture_output=True)
        began = time.time()
        got = replay(trajectory)
        original = trajectory["info"]["submission"]
        folder = args.out / kind / task
        folder.mkdir(parents=True, exist_ok=True)
        info = {**trajectory["info"], "exit_status": "Submitted", "submission": got["patch"]}
        saved = {**trajectory, "info": info}
        (folder / f"{task}.traj.json").write_text(json.dumps(saved), encoding="utf-8")
        preds = args.out / kind / "preds.json"
        known = json.loads(preds.read_text(encoding="utf-8")) if preds.exists() else {}
        known[task] = {
            "model_name_or_path": trajectory["info"]["config"]["model"]["model_name"],
            "instance_id": task,
            "model_patch": got["patch"],
        }
        preds.write_text(json.dumps(known), encoding="utf-8")
        row = {
            "id": task,
            "kind": kind,
            "seconds": round(time.time() - began),
            "same_submission": got["submission"] == original if kind == "check" else None,
            "collected_is_submission": got["patch"] == original if kind == "check" else None,
            **got,
        }
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        shown = {k: v for k, v in row.items() if k not in ("submission", "patch")}
        shown["exit_codes_differ"] = len(got["exit_codes_differ"])
        print(shown, "patch lines", got["patch"].count("\n"), flush=True)


if __name__ == "__main__":
    main()

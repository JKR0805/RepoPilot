# RepoPilot

A repository-level coding agent harness: a LangGraph loop with a fixed set of tools, a
network-less container per task, hard budgets, a JSONL trace, and scoring by the official
SWE-bench harness. See [docs/PLAN.md](docs/PLAN.md) for why and [docs/BUILD_SPEC.md](docs/BUILD_SPEC.md) for what.

**Status:** the code is built and tested, and the three configurations have each run once on a
50-task sample of SWE-bench Verified with one model (Nemotron 3.5 Super on NVIDIA's free API).
The mini-swe-agent baseline resolved 31, the tools-only agent 22 and the plan-and-review agent 15.
Three repeats of ten of the tasks gave mostly the same outcomes. This is a sample, not a
leaderboard result. See [docs/results.md](docs/results.md), [docs/failures.md](docs/failures.md) for
why runs failed, and [docs/pilot.md](docs/pilot.md) for the earlier trials.

The tools were then changed (version 2) and measured on 50 new tasks, of which 49 could be scored. The
tools-only agent went from 15 to 24, a clear gain. The plan-and-review agent went from 15 to 20, which
could be chance. The baseline resolved 28, ahead of both. See [docs/results_v2.md](docs/results_v2.md).

The tools-only agent was then changed again. Version 5 keeps the model's full history, and on its last
step it is made to hand in its changes. On 100 new tasks, of which 99 could be scored, it resolved 74
and the baseline 62. That lead depends on the forced last step: if every run ended that way counts as
unresolved, it is 69 against 62, which could be chance. The agent is also warned when its steps run out,
which the baseline is not. If the baseline's unfinished changes are counted too, it has 69 against 74,
which could also be chance. On both planned scores it is less than 10 points behind the baseline, the mark set
beforehand for having caught up. See [docs/results_v3.md](docs/results_v3.md).

To see whether its lead depends on that ending, the baseline was given the same warnings and a forced finish,
and both ran on 200 new tasks, of which 198 could be scored. The tools-only agent still led, with 139 resolved
against 122 (exact McNemar p = 0.0015). The 95% interval of the lead is 3.5 to 13.5 points. This is one model
with one run per task, and it does not show what causes the lead. See [docs/results_v4.md](docs/results_v4.md).

## Set up (WSL2 Ubuntu, Docker Desktop running with WSL integration)

```bash
export UV_PROJECT_ENVIRONMENT=$HOME/.venvs/repopilot   # keep the venv off the Windows drive
uv sync
docker pull python:3.11-bookworm                       # for the container tests
uv run pytest && uv run ruff check src tests && uv run mypy
```

## Before the first model run

The agent can run Python scripts (`run_python`) as well as tests, so the container is what contains it.

1. Put the model ID in `configs/b1_tools.yaml` and `configs/b2_plan_review.yaml`.
2. Add its price, with source and date, to `configs/prices.yaml`.
3. Export the provider's API key on the host.

## Commands

```bash
repopilot sanity  --instances instances/lite_dev_sanity3.txt --dataset SWE-bench/SWE-bench_Lite --split dev
repopilot run     --config configs/b1_tools.yaml --instances FILE --out runs/b1 --max-total-cost 5
repopilot score   --run runs/b1 --dataset SWE-bench/SWE-bench_Lite --split dev
repopilot compare runs/b1 runs/b2
repopilot summary runs/b1
```

The baseline is described in `scripts/run_baseline.md`; where this code differs from the spec,
and why, in `docs/decisions.md`.

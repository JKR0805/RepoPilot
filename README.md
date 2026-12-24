# RepoPilot

A repository-level coding agent harness: a LangGraph loop with a fixed set of tools, a
network-less container per task, hard budgets, a JSONL trace, and scoring by the official
SWE-bench harness. See [docs/PLAN.md](docs/PLAN.md) for why and [docs/BUILD_SPEC.md](docs/BUILD_SPEC.md) for what.

**Status:** the code is built and tested, and a five-task pilot has run with one model (Nemotron
3.5 Super on NVIDIA's free API). Run once each, the baseline solved 3 of 5, the tools-only agent 2
and the plan-and-review agent 2. That is too small to rank them. The step limit has since been
raised from 40 to 60. The 50-instance comparison has not been run. See [docs/pilot.md](docs/pilot.md).

## Set up (WSL2 Ubuntu, Docker Desktop running with WSL integration)

```bash
export UV_PROJECT_ENVIRONMENT=$HOME/.venvs/repopilot   # keep the venv off the Windows drive
uv sync
docker pull python:3.11-bookworm                       # for the container tests
uv run pytest && uv run ruff check src tests && uv run mypy
```

## Before the first model run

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

# B0: the mini-swe-agent baseline

Pinned version: **mini-swe-agent 3.1.0**, installed apart from this package. It has been run on
three development tasks (see [docs/pilot.md](../docs/pilot.md)) with the command below.

```bash
uv venv --python 3.11 ~/.venvs/mini
VIRTUAL_ENV=~/.venvs/mini uv pip install mini-swe-agent==3.1.0

~/.venvs/mini/bin/mini-extra swebench \
  --subset lite --split dev \
  --model PROVIDER/MODEL \
  --filter '^(ID1|ID2)$' \
  -c swebench.yaml -c configs/b0_overrides.yaml \
  --environment-class docker \
  -w 1 -o runs/b0-raw
```

Build the `--filter` expression from the same instance list the RepoPilot configurations use.
`--subset verified --split test` selects the Verified sample.

A model that LiteLLM has no entry for also needs `export MSWEA_COST_TRACKING=ignore_errors`, and
`model.context_window` set, without which it stops before the first call. `MSWEA_CONFIGURED=true`
skips the first-run set-up prompt.

`configs/b0_overrides.yaml` sets the limits below, turns the container's network off and gives it
the memory, CPU and process limits of the RepoPilot container.

| `Limits` field | Baseline setting |
|---|---|
| `max_steps` | `agent.step_limit` (default 250, so it must be set) |
| `max_cost_usd` | `agent.cost_limit` (default 3.0) |
| `max_wall_s` | `agent.wall_time_limit_seconds` |
| `tool_timeout_s`, `test_timeout_s` | one command timeout, `environment.timeout` (default 60) |
| `max_input_tokens`, `max_identical_calls` | no equivalent |

Then import, score and compare:

```bash
repopilot import-baseline --from runs/b0-raw --out runs/b0
repopilot score --run runs/b0 --dataset SWE-bench/SWE-bench_Lite --split dev
repopilot compare runs/b0 runs/b1
```

## Mismatches to report with any result

- A run that is stopped by a limit is scored as an empty patch in every configuration, because\n  mini-swe-agent submits nothing then (decision 17).\n\n- The baseline prices calls with litellm's cost table; RepoPilot uses `configs/prices.yaml`.
  Compare token counts as well as dollars.
- The baseline has a real shell; RepoPilot has a fixed tool set. That is the point of the comparison.
- One command timeout in the baseline against separate tool and test timeouts here.
- The baseline container's network and resource limits come from the override file, not from
  `DockerSandbox`: capabilities are not dropped there.
- mini-swe-agent does not pin the dataset revision. Record the revision it loaded.

## B0-E: the baseline with RepoPilot's ending

`scripts/b0_same_ending.py` takes the same arguments as `mini-extra swebench` and adds the step warnings and
forced finish of B1 version 5 (decision 27). Run it with the Python of the mini-swe-agent environment. A
forced run has `"forced": true` under `info.ending` in its trajectory.

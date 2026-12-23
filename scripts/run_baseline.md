# B0: the mini-swe-agent baseline

Pinned version: **mini-swe-agent 3.1.0**, installed apart from this package. Options below were
read from its installed source on 2026-12-23. **No baseline run has been made yet.**

```bash
uv venv --python 3.11 ~/.venvs/mini
VIRTUAL_ENV=~/.venvs/mini uv pip install mini-swe-agent==3.1.0

~/.venvs/mini/bin/mini-extra swebench \
  --subset lite --split dev \
  --model PROVIDER/MODEL \
  --filter '^(ID1|ID2)$' \
  -c swebench.yaml \
  -c agent.step_limit=40 \
  -c agent.cost_limit=1.0 \
  -c agent.wall_time_limit_seconds=1800 \
  --environment-class docker \
  -w 1 -o runs/b0-raw
```

Build the `--filter` expression from the same instance list the RepoPilot configurations use.
`--subset verified --split test` selects the Verified sample.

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

- **Decide before the pilot:** on `LimitsExceeded` and `TimeExceeded` mini-swe-agent submits an
  empty patch, while RepoPilot submits its partial patch. The spec wants all configurations
  treated alike, and as it stands the difference favours B1 and B2. Either score B1 and B2 with
  empty patches on limit states, or recover the baseline's working diff from its container.

- The baseline prices calls with litellm's cost table; RepoPilot uses `configs/prices.yaml`.
  Compare token counts as well as dollars.
- The baseline has a real shell; RepoPilot has a fixed tool set. That is the point of the comparison.
- One command timeout in the baseline against separate tool and test timeouts here.
- Network and resource limits of the baseline container are its own. Check them
  (`environment.run_args`) and record them before a measured run.
- mini-swe-agent does not pin the dataset revision. Record the revision it loaded.

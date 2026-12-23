# RepoPilot — Implementation Plan

Companion to [PLAN.md](PLAN.md), which holds the rationale, benchmark audit and sources. This document says how I'll build it. It contains no code and nothing here has been executed. **VERIFY** marks facts to check at build time; **DECIDE** marks choices made at a named point.

---

## 1. Outcome

1. A single-agent harness that takes an issue and a repository at a commit, works inside an isolated container through a validated tool gateway, and emits a patch, a trace and a terminal state.
2. Hard limits on steps, tokens, dollars and wall-clock, enforced by a LangGraph orchestrator that checkpoints after every node and resumes after a crash.
3. Official scoring of predictions with the unmodified SWE-bench harness.
4. A controlled comparison against mini-SWE-agent at equal model and budget on a seeded 50-instance sample.
5. A classified failure log and a report.

## 2. Environment and prerequisites

| Item | Choice | Note |
|---|---|---|
| OS | **WSL2 (Ubuntu) on Windows 11**, with Docker Desktop's WSL backend | The SWE-bench harness targets Linux x86_64; do not run it from PowerShell |
| Disk | 120 GB free for local evaluation, per the harness docs | Move the WSL virtual disk and Docker data root to a drive with space **before** starting. If unavailable, use the cloud evaluation path |
| RAM / CPU | 16 GB / 8 cores recommended by the docs | Set worker count below `min(0.75 × cores, 24)` and base it on what Docker is allotted |
| Python | 3.11 | |
| Model access | One inexpensive tool-calling model for the main matrix; optionally a stronger one for a small subset | Keys only on the host orchestrator, never in the agent container |
| Evaluation backend | DECIDE in Phase 0: local Docker, the harness's Modal backend, or `sb-cli` | **VERIFY** current free allowances and pricing for the cloud options |

Dependencies to pin: `swebench` (harness, exact version), `mini-swe-agent` (exact version), `datasets`, a Docker SDK, a provider SDK or LiteLLM as the model adapter, `langgraph` and `langgraph-checkpoint-sqlite` (exact versions), `pydantic`, `pytest`, `ruff`, `mypy`. Use only these two LangChain-ecosystem packages: no prebuilt agents, chat-model wrappers or LangSmith.

**VERIFY before starting:** the row count and split names of the SWE-bench Lite dataset at the pinned revision (official sources disagree: 534 versus 300 + 23); whether Verified instance images can be pulled prebuilt for my sample rather than built locally; the SWE-bench Pro V2 evaluation command and image registry.

## 3. Repository layout

```
repopilot/
  pyproject.toml  README.md  LICENSE
  src/repopilot/
    schema.py                 # task, tool call, trace event, terminal state, run summary
    tasks/
      swebench.py             # loads instances, strips gold fields
      custom.py               # local task format
      sample.py               # seeded, stratified sampling -> instance list file
    sandbox/
      container.py            # create / exec / copy / destroy
      limits.py               # cpu, memory, pids, disk, network
    tools/
      registry.py             # schemas and dispatch
      fs.py                   # list_files, read_range
      search.py               # search_text, find_symbol
      edit.py                 # apply_edit
      tests.py                # run_tests (allow-listed)
      diff.py                 # show_diff
      guards.py               # path, size and command validation
    agent/
      state.py                # graph state (serialisable data only)
      nodes.py                # limit check, model call, tool execution, review, approval, finalize
      graph.py                # LangGraph StateGraph, edges, SQLite checkpointer
      orchestrator.py         # run_task: fresh run, resume, approval resume
      prompts/                # versioned prompt files
      model.py                # provider adapter
      budget.py               # token and cost accounting from a price snapshot
    review/
      checks.py               # deterministic diff checks
    trace/
      writer.py  reader.py
    scoring/
      predictions.py          # writes the harness's prediction format
      run_harness.py          # invokes the official harness as a subprocess
      results.py              # parses harness reports
    analysis/
      compare.py              # paired tests, intervals
      taxonomy.py             # failure labelling helpers
    cli.py
  configs/
    b1_tools.yaml  b2_plan_review.yaml  budgets.yaml  prices_YYYY-MM-DD.yaml
  instances/
    lite_dev.txt  verified_sample50_seed<seed>.txt  pro_hard51.txt
  custom_tasks/
  runs/                       # git-ignored: traces, patches, logs
  tests/
    escape/                   # sandbox and guard tests
  docs/  threat_model.md  pilot.md  report.md
```

## 4. Data contracts

**Task (what the agent may see):** `instance_id`, `repo`, `base_commit`, `problem_statement`, `image_ref`, optional `hints` (off by default). The loader **removes** `patch`, `test_patch`, `FAIL_TO_PASS` and `PASS_TO_PASS` and a test asserts they are absent from the object handed to the agent process.

**Tool call:** `call_id`, `tool`, `arguments` (validated), `started_at`, `duration_ms`, `exit_status`, `output` (truncated to a limit), `truncated` flag, `rejected_reason` when a guard blocks it.

**Trace event (JSONL, append-only):** `seq`, `ts`, `state`, `kind` (model_request | model_response | tool_call | state_change | checkpoint | limit_hit | error | resume | approval), payload, running totals (`steps`, `input_tokens`, `output_tokens`, `cached_tokens`, `cost_usd`).

**Terminal state:** one of `submitted`, `gave_up`, `step_limit`, `token_limit`, `cost_limit`, `timeout`, `sandbox_error`, `model_error`, `harness_error`, `rejected` (optional approval only).

**Run summary:** `instance_id`, `config`, `model_id`, `terminal_state`, `patch_path`, `files_changed`, `lines_added`, `lines_removed`, `test_files_touched`, `steps`, `tokens`, `cost_usd`, `wall_seconds`, `resolved` (filled only from the harness), `failure_label` (filled by hand).

**Experiment manifest:** dataset ID and revision, instance list file and its hash, sampling seed, harness version, image digests, model ID, prompt file hashes, tool schema hash, budgets, price snapshot, code commit, host hardware, LangGraph and checkpointer versions.

## 5. Component specifications

### Sandbox

- One container per task from the benchmark's instance image; destroyed afterwards.
- Runs as a non-root user; no privileged mode; all capabilities dropped; no Docker socket.
- Network disabled at run time. Dependencies are already in the instance image.
- Limits: CPU, memory, process count, and a wall-clock timeout per command and per task.
- Only the workspace is writable. No host directories mounted other than a dedicated per-task volume.
- No secrets in the container environment. The model API is called from the host orchestrator.

### Tool gateway

The model never gets a raw shell. Each tool has a typed schema; every call passes guards before execution.

| Tool | Inputs | Guards |
|---|---|---|
| `list_files` | directory, depth | Path must resolve inside the workspace; result count capped |
| `search_text` | pattern, optional path glob | Timeout; result count capped |
| `find_symbol` | name | Implemented with grep-style search first; a real index only if the pilot shows a need |
| `read_range` | file, start line, end line | Inside workspace; maximum lines per call |
| `apply_edit` | file, exact old text, new text | Inside workspace; old text must match exactly once; file size cap; edits under test directories are **recorded and flagged**, and blocked in the strict configuration |
| `run_tests` | test selector | Only the repository's test command with a selector; no arbitrary commands; timeout |
| `show_diff` | — | Read-only |
| `finish` | summary | Triggers final diff capture |

Guard failures are returned to the model as a structured refusal and logged; they count as a step.

### Orchestrator

Built as an explicitly authored LangGraph `StateGraph` (nodes: setup, limit check, model call, tool execution, review, optional approval, finalize); BUILD_SPEC 5.8 has the exact nodes and edges. Working phases: `inspect → plan → edit ⇄ test → revise`. In configuration B1 the `plan` phase is skipped. Transitions are driven by tool use, not by the model declaring them.

Graph state holds only serialisable data. The sandbox, model client and trace writer are passed in, never stored, so the checkpoint file holds no secrets. Messages stay as OpenAI-format dicts and go through the LiteLLM adapter, so the framework does not change prompts or token accounting. LangSmith tracing is forced off.

Before every model request the orchestrator checks: steps, tokens, dollars, wall-clock. Any breach ends the run in the matching terminal state and still captures the current diff as the prediction (**DECIDE** in the pilot whether a partial patch is submitted or an empty one; apply the same rule to every configuration).

Loop protection: identical consecutive tool calls beyond a small count end the run as `gave_up`.

Context management: tool outputs truncated to a fixed size; older outputs summarised or dropped by a documented rule that is identical across configurations.

### Checkpointing

LangGraph's SQLite checkpointer saves state after every node (`durability="sync"`). After each successful edit the workspace diff against the base commit (including new files) is stored in state. On restart the orchestrator resets the workspace to that diff, in the same container or a fresh one, then lets LangGraph re-run the interrupted node. This prevents an edit being applied twice. Spend is recounted from the trace, which is written before each checkpoint, so a model call lost in the crash is still billed. A resumed run is flagged in its summary.

**Optional approval:** with `require_approval` on, the graph pauses before finalising (`interrupt()`), showing the diff and review flags; `repopilot approve` resumes it. Off in every benchmark configuration.

### Reviewer (configuration B2)

Deterministic checks on the final diff: touches test files; touches files unrelated to any file read during the run; exceeds a size threshold; leaves syntax errors (a compile check inside the container). A failed check sends one bounded revision request to the model. A model-based review is an optional later ablation.

### Scoring

The agent's diff is written in the harness's prediction format. The official harness runs in a separate process (or cloud backend) with no code from this repository in its path. `resolved` comes only from the harness report.

### Baseline

mini-SWE-agent run unmodified with the same model ID, and with step and cost limits matched as closely as its options allow. Any mismatch is documented.

## 6. Work breakdown

Effort: S ≈ a few sessions, M ≈ about a week part-time, L ≈ several weeks.

### Phase 0 — Harness bring-up (M) — do this before writing any agent code

| # | Task | Output | Check |
|---|---|---|---|
| 0.1 | Set up WSL2, relocate Docker storage, confirm free disk | notes | Disk and resource settings recorded |
| 0.2 | Install the pinned harness; load the Lite dataset; write down row counts and splits at the pinned revision | `instances/lite_dev.txt` | Resolves the 534 versus 300+23 discrepancy for my snapshot |
| 0.3 | Score the **gold patch** on 3 dev instances | reports | All resolved |
| 0.4 | Score an **empty patch** on the same 3 | reports | All unresolved |
| 0.5 | Measure disk used, build or pull time, evaluation time per instance | `docs/pilot.md` | Extrapolate to 50 instances |
| 0.6 | Try the cloud backend on the same 3 instances; record cost and time | notes | DECIDE the evaluation backend |

### Phase 1 — Baseline (S–M)

| # | Task | Output | Check |
|---|---|---|---|
| 1.1 | Run mini-SWE-agent on 10 dev instances with the chosen inexpensive model | predictions, logs | Scored officially |
| 1.2 | Record tokens, cost and time per task | table | Replaces the estimates in PLAN.md |
| 1.3 | If the baseline resolves nearly everything, the model has no headroom: DECIDE a weaker model or move emphasis to the Pro subset | decision note | |

### Phase 2 — Sandbox and tools (M)

| # | Task | Output | Check |
|---|---|---|---|
| 2.1 | Container lifecycle with limits | `sandbox/` | A fork bomb and a memory hog are contained |
| 2.2 | Guards | `tools/guards.py` | Tests: `..` traversal, absolute paths, symlink escape, oversized read, disallowed command |
| 2.3 | Tools one by one, each with unit tests against a small fixture repository | `tools/` | |
| 2.4 | Escape test suite: network call fails; host path unreachable; no credentials in environment; harness files not present | `tests/escape/` | Runs in CI where Docker is available |
| 2.5 | Threat model document | `threat_model.md` | Assets, actors, surfaces, controls, exclusions |

### Phase 3 — Orchestrator (M–L)

| # | Task | Output | Check |
|---|---|---|---|
| 3.1 | Model adapter with tool calling, retries with backoff on rate limits, and usage capture | `agent/model.py` | A scripted fake model drives tests without API calls |
| 3.2 | Budget accounting from a dated price file | `agent/budget.py` | Unit tests on arithmetic, including cached tokens |
| 3.0 | LangGraph spike: contract tests on toy graphs for crash-and-resume, SQLite persistence across saver instances, interrupt/resume, plain dict messages, recursion limit | `tests/test_langgraph_contract.py` | All pass on the pinned version; if not, **DECIDE**: fix inside `graph.py` or fall back to the plain loop (BUILD_SPEC 5.8) |
| 3.3 | Graph: nodes, edges, limit checks | `agent/state.py`, `nodes.py`, `graph.py`, `orchestrator.py` | With the fake model: every limit produces its terminal state; `Budget` always ends the run before LangGraph's recursion limit |
| 3.4 | Trace writer and reader | `trace/` | A trace replays to the same summary |
| 3.5 | Checkpoint and resume | `tests/test_resume.py` | Crash inside tool execution (exception and forced kill), resume in the same and in a fresh sandbox: identical final patch, no double edit, lost model call billed; summary flags the resume |
| 3.5a | Optional approval node | | Pause, accept and reject paths; nothing runs twice |
| 3.6 | Prompts for B1 and B2, versioned as files | `prompts/` | Hashes in the manifest |
| 3.7 | Deterministic reviewer | `review/checks.py` | Unit tests on crafted diffs |
| 3.8 | Leakage test: assert gold fields never reach the agent process or container | test | |

### Phase 4 — Pilot (S)

| # | Task | Output | Check |
|---|---|---|---|
| 4.1 | Run B0, B1, B2 on 5 dev instances | traces | Every run reaches a named terminal state |
| 4.2 | Token and cost profile; cache hit behaviour; checkpoint overhead per step | `pilot.md` | Budget for the main matrix computed from measurements; overhead reported |
| 4.3 | Fix defects; freeze prompts, tool schemas and budgets | tagged commit | No changes after this without rerunning everything |
| 4.4 | Create the seeded, difficulty-stratified 50-instance Verified sample | instance list + hash | Sample drawn **after** freezing, never re-drawn |

### Phase 5 — Main matrix (L)

| # | Task | Output | Check |
|---|---|---|---|
| 5.1 | B0, B1, B2 on the 50-instance sample | traces, predictions | Experiment budget cap respected |
| 5.2 | Official scoring | harness reports | Report retained with each run |
| 5.3 | Variance: rerun 10 instances three times per configuration | spread | |
| 5.4 | Optional: SWE-bench Pro V2 HARD-51 or a seeded 50-task sample, using its own evaluation path | results | Reported in a separate table with dataset version stated |
| 5.5 | Optional B3: stronger model on 15 instances | results | |
| 5.6 | Custom tasks (10–15) probing limits and test-edit behaviour | results | Labelled custom |

### Phase 6 — Analysis and report (M)

| # | Task | Output | Check |
|---|---|---|---|
| 6.1 | Paired comparison (McNemar on discordant pairs), intervals, cost per resolved task | tables | |
| 6.2 | Terminal-state distribution per configuration | table | |
| 6.3 | Hand-label every unresolved run with the taxonomy; read every resolved patch for scope violations | labelled summaries | |
| 6.4 | Select examples: two accepted patches, two rejected, one loop, one guard block | appendix | |
| 6.5 | Report with the subset stated in the title and abstract | `docs/report.md` | Includes the contamination caveat |

## 7. Test plan

| Layer | What |
|---|---|
| Unit | Guards, tool behaviour on a fixture repository, budget arithmetic, state transitions with a fake model, reviewer checks, LangGraph contract tests |
| Resilience | Simulated crashes mid-node, resume in the same and a fresh sandbox |
| Security | Escape suite; leakage test |
| Integration | One fixture task end to end with the fake model, producing a known patch |
| Harness sanity | Gold patch resolved, empty patch unresolved — rerun whenever the harness version changes |
| CI | Lint, types, unit tests on every push; Docker-dependent tests on a self-run basis if hosted runners are too small |

## 8. Reproducibility record

Everything in the experiment manifest (section 4), plus harness reports, and a statement of deviations (resumed runs, excluded instances with reasons, any instance whose image failed to build).

## 9. Decision points

| When | Decision | Default |
|---|---|---|
| Phase 0.6 | Evaluation backend | Cloud if local disk is short |
| Phase 1.3 | Main-matrix model | Cheapest tool-calling model with visible headroom |
| Phase 4.2 | Per-task budget and step limit | Set so that the baseline finishes most tasks within it |
| Phase 4.2 | Partial versus empty patch on limit breach | Submit the partial patch |
| After 5.2 | Whether to run the Pro subset | Yes if budget remains |
| After 6.1 | Whether a multi-agent variant is justified | No unless B2 clearly beats B1 |

## 10. Definition of done

- [ ] Gold and empty patches score correctly on the pinned harness
- [ ] Escape and leakage tests pass
- [ ] Every run ends in a named terminal state with a complete trace
- [ ] Limits enforced in code and demonstrated with a fake model
- [ ] LangGraph contract tests pass on the pinned version (or the fallback is recorded in `docs/decisions.md`)
- [ ] A run killed mid-node (`os._exit`, not just an exception) resumes to the same patch with the scripted model
- [ ] 50-instance sample × three configurations scored officially
- [ ] Paired comparison, cost per resolved task, variance estimate
- [ ] Every failure labelled; patch examples included
- [ ] Report states the subset, dataset revisions and the saturation caveat

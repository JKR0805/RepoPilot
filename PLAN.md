# RepoPilot — Repository-Level Coding Agent (Plan)

**Skill category:** Agent engineering · **Status:** planning only, nothing built or run · **Facts verified:** 2026-11-16 unless stated; LangGraph facts 2026-12-07

Labels: **[F]** sourced fact · **[R]** decision · **[A]** assumption or estimate to be measured · **UNVERIFIED** not confirmed from a primary source.

---

## A. Executive definition

| | |
|---|---|
| Problem | Turn an issue into a tested, reviewable patch inside a sandbox, with hard limits on steps, cost and blast radius. |
| User | A developer who wants a draft patch plus the evidence (tests run, trace, diff) needed to review it. |
| Why it matters | The agent loop is easy; containment, budget enforcement, reproducible evaluation and honest failure reporting are where real deployments fail. |
| What it proves | Tool design, sandboxing, state and termination control on a durable LangGraph orchestrator, benchmark protocol discipline, cost accounting, failure analysis. |
| Differentiator | An **ablation against a minimal bash-only agent at equal model and budget**, on a model weak enough to leave headroom, with a classified failure log. Not a leaderboard attempt. |
| **Decision** | **Go, with reduced scope:** my original premise needs correcting first (see B). |

## B. Market and premise check

**My original premise is partly out of date.**

- OpenAI announced on 23 Feb 2026 that it no longer reports SWE-bench Verified, citing flawed tests and training-data contamination, and recommends SWE-bench Pro [F via search summaries; I couldn't load the primary page (HTTP 403); re-read before relying on it].
- A third-party tracker lists frontier models at about 96–97% on Verified with a minimal agent and has stopped running new models because the benchmark is saturated [F, third-party, not the official leaderboard].
- The official "bash-only" leaderboard evaluates models with mini-SWE-agent, a ReAct loop with no special tools, on the 500 Verified instances [F]. mini-SWE-agent describes itself as about 100 lines of Python [F].

**Consequences [R]:**

1. A Verified resolved-rate from a frontier model shows nothing about the agent; the model does the work and the tasks are likely memorised.
2. The baseline every scaffold must beat is the bash-only loop. If repository search, planning and a reviewer do not beat it at equal budget, that is the finding.
3. To see any effect of scaffolding, evaluate on a **cheaper or open-weight model with headroom**, and add a less-contaminated task source.

| Existing tool | Status | Reuse or not |
|---|---|---|
| mini-SWE-agent, SWE-agent | MIT [F, secondary] | **Run mini-SWE-agent as the baseline**; do not reimplement it |
| OpenHands | Licence reported inconsistently (MIT core vs custom) — **UNVERIFIED** | Reference only |
| Aider | Apache-2.0 [F, secondary] | Reference only |
| Claude Code, Codex and similar products | Mature commercial agents | Do not compete; the portfolio value is the measured harness, not the product |
| SWE-bench harness, Modal backend, `sb-cli` | Official evaluation paths [F] | **Use unmodified** for scoring |

**Orchestration framework [R]:** build the orchestrator as an explicitly authored **LangGraph** `StateGraph`, with the tools, sandbox, budgets and LiteLLM model adapter kept as plain project code.

- LangGraph reached 1.0 in October 2025 with a promise of no breaking changes until 2.0; the latest release found on 2026-12-07 was 1.2.25 [F, release from PyPI listings via search; pin the exact version]. With a checkpointer, a run resumes from the start of the node where it stopped; durability modes are `exit`, `async` and `sync`; `interrupt()` pauses a run for human input and `Command(resume=...)` continues it [F, LangGraph docs]. The docs require nodes to be deterministic and idempotent, with side effects wrapped, for resume to be correct [F].
- Why: the plan already needed explicit states, checkpoint and resume after a forced kill, and a human approval gate. These are LangGraph's core features, and LangChain/LangGraph appear in roughly a third of agentic-AI job postings [F, small third-party samples]. Using it here shows the framework and the engineering underneath it.
- Not used: prebuilt agents (`create_react_agent` / `create_agent`), LangChain chat-model wrappers, LangChain tool abstractions, LangSmith. Messages stay as OpenAI-format dicts sent through LiteLLM, so the B1/B2 prompts and token accounting are unaffected by the framework.
- The framework is infrastructure, not an experimental arm: B1 and B2 run on the same graph, and the comparison with mini-SWE-agent measures scaffolding, not frameworks. Checkpoint overhead per step is measured and reported.

## C. Benchmark audit

| Dataset | Verified facts | Role [R] |
|---|---|---|
| **SWE-bench Lite** | **Official sources disagree:** the repo's dataset guide says "534 instances"; swebench.com/lite says 300 test + 23 dev [F both]. | Use the **23 dev instances** only, for harness bring-up. Count rows at the pinned HF revision and report that number. |
| **SWE-bench Verified** | 500 instances, `test` split, has a `difficulty` field, HF ID `SWE-bench/SWE-bench_Verified` [F]. Contamination and saturation concerns as above. | A seeded, difficulty-stratified **50-instance sample** for protocol comparability. Always labelled "50-instance sample, not a leaderboard result". |
| **SWE-bench Pro V2** | MIT repo; HF `ScaleAI/SWE-bench_Pro`; V2 default config has 642 tasks across 11 repositories; a HARD-51 subset exists; public per-instance images on GHCR; Modal recommended, local Docker marked beta; V1 (731 tasks) scores are not comparable [F]. A third-party audit alleging grader errors is unconfirmed [F, secondary]. | Second, less-saturated source: HARD-51 or a seeded 50-task sample. Licence of the underlying repositories' code is **UNVERIFIED** — do not redistribute task content. |
| **SWE-bench Multilingual** | 300 instances, 9 languages, 42 repositories [F]. | Optional extension. |
| **Custom tasks** | 10–15 issues written against a small maintained repository of my choosing. | Tests agent-specific behaviour (limits, refusal to edit tests). Reported separately, never mixed. |

**Leakage controls [R]:** the agent container receives only the problem statement and the repository at the base commit; `patch`, `test_patch`, `FAIL_TO_PASS` and `PASS_TO_PASS` fields never enter the agent process; no network at run time so the upstream fix cannot be fetched; scoring happens in a separate process using the official harness.

## D. Feasibility and resources

- **Official local requirements:** at least 120 GB free disk at any cache level, 16 GB RAM recommended, 8+ cores recommended, x86_64 recommended with arm64 experimental; `env` cache level ≈100 GB, `instance` level ≈2,000 GB; worker count below `min(0.75 × cores, 24)` [F].
- **Low-cost path [R]:** avoid local image builds. Use the harness's Modal backend (`--modal true`) or `sb-cli` [F both exist]; their free allowances and current pricing are **UNVERIFIED** and must be checked before planning volume. Whether a 50-instance subset materially reduces the 100 GB local footprint is **UNVERIFIED**; measure on 5 instances.
- **Model cost [A, to be replaced by a 5-task pilot]:** assume ~1.5M input tokens per task before caching. 50 tasks × 3 configurations ≈ 225M input tokens. At Claude Haiku 5.5's $0.10/MTok that is about $23 plus output; at Sonnet 5.5's $2/MTok about $450 [prices F, list cached 2026-11-03]. Therefore: Haiku-class or an open-weight model for the main matrix; a stronger model on at most 10–20 tasks. Prompt caching will lower these figures; do not assume how much.
- **Hard cap [R]:** a per-task dollar and step limit enforced by the orchestrator, and a per-experiment budget that stops the run.
- **Riskiest unknown:** end-to-end harness reliability on my machine (Docker on Windows/WSL2, disk, image pulls). Proof of concept: one Lite dev instance, gold patch scored as resolved and an empty patch scored as unresolved, before any agent work.

## E. Architecture

```
task (issue text + repo@commit) ─> orchestrator (LangGraph StateGraph + SQLite checkpointer; budgets, deadlines)
        │                                   │
        │                        model adapter (tool calling)
        ▼                                   │
   sandbox container  <── tool gateway ─────┘        (validates every call against the tool schema and workspace root)
   (no network, non-root, cpu/mem/pid/disk limits)
        │
        └─> diff + trace + test log ─> reviewer checks ─> prediction file ─> official harness (separate process) ─> result
                                                              └─> human approval ─> draft PR (optional, never automatic)
```

| Component | Responsibility |
|---|---|
| Orchestrator | A LangGraph `StateGraph` with nodes for the limit check, model call, tool execution, review and finalisation, joined by conditional edges. Tracks the working phase `inspect → plan → edit → test → revise` and ends in a named terminal state (`submitted`, `step_limit`, `token_limit`, `cost_limit`, `timeout`, `sandbox_error`, `model_error`, `gave_up`). Graph state holds only serialisable data (messages, counters, phase, workspace patch); the sandbox, model client and trace writer are injected, never stored. |
| Tool gateway | `list_files`, `search_text`, `find_symbol`, `read_range` (bounded lines), `apply_edit` (string replacement inside workspace), `run_tests` (allow-listed commands), `show_diff`. Typed inputs; path traversal rejected. |
| Sandbox | One ephemeral container per task from the benchmark's image; no host mounts except the workspace volume; no credentials; network disabled. |
| Trace store | Append-only JSONL per task: tool call, arguments, truncated output, tokens, cost, duration. |
| Checkpoint | LangGraph's SQLite checkpointer saves graph state after every node (`durability="sync"`). After each successful edit the workspace diff against the base commit is stored in state, so a resumed run can rebuild the workspace even in a fresh container. On resume the workspace is reset to that diff before the interrupted node re-runs, and spend is recounted from the trace, so a repeated step is neither applied twice nor left unbilled. |
| Reviewer | Deterministic checks first: test files modified? files outside expected scope? diff size? Optional model review as an ablation. |
| Approval | Any action outside the sandbox requires a human. An optional approval node uses LangGraph's `interrupt()` to pause before finalising, showing the diff and review flags; off by default and never used in the benchmark matrix. |

**Deliberate simplifications [R]:** single agent; files and a SQLite checkpoint database instead of PostgreSQL/Redis (one writer, no queue); no OpenTelemetry stack and no LangSmith (the JSONL trace is the artefact; GenAI semantic conventions are still at Development status [F, secondary]). LangSmith tracing is forced off because it would send repository contents and prompts to an external service. A multi-agent supervisor is added only if an experiment shows a gain.

**Threat model:** issue text and repository contents are untrusted and may contain instructions. Assets: host filesystem, credentials, benchmark integrity. Controls: no secrets in the container, no network, tool gateway rather than raw shell on the host, the agent cannot write outside the workspace or touch the harness, resource limits. Out of scope: container-escape exploits.

## F. Scope and roadmap

**MVP:** single-agent loop, seven tools, sandbox, budgets, trace, official scoring on 50 Verified-sample instances, baseline comparison, failure taxonomy.
**Non-goals:** leaderboard submission, multi-agent orchestration, IDE integration, automatic PR creation or merging, non-Python repositories.
**Optional:** SWE-bench Pro subset, model reviewer, symbol index, second model.

| # | Milestone | Deliverable | Depends on | Acceptance | Effort |
|---|---|---|---|---|---|
| 1 | Harness bring-up | Gold and empty patches scored on 3 dev instances | — | Results match expectation; disk and time recorded | M |
| 2 | Baseline | mini-SWE-agent on 10 dev instances | 1 | Predictions scored officially; cost per task measured | S–M |
| 3 | Sandbox and tool gateway | Tools with validation tests | 1 | Escape attempts (path traversal, network, test edits) blocked in tests | M |
| 4 | Orchestrator | LangGraph spike, then the graph with budgets, checkpointer and resume | 3 | Spike confirms resume re-runs the interrupted node; every run ends in a named terminal state; a run killed mid-node resumes with the same final patch (scripted model) and no double-applied edit | M–L |
| 5 | Pilot | 5 tasks, full pipeline | 2, 4 | Token and cost profile replaces the estimates in section D | S |
| 6 | Main matrix | 50-instance sample × configurations | 5 | Complete logs; every failure classified | L |
| 7 | Report | Results, taxonomy, accepted/rejected patch examples | 6 | Subset clearly labelled | S |

## G. Experimental plan

**Question:** at equal model and equal per-task budget, do structured repository tools and a plan/review step improve resolved rate or cost per resolved task over a bash-only loop?

| Config | Description |
|---|---|
| B0 | mini-SWE-agent, bash-only (reference baseline) |
| B1 | RepoPilot loop, tools only, no planning step |
| B2 | B1 + explicit plan + deterministic reviewer |
| B3 (optional) | B2 with a stronger model on a 15-task subset |

- **Primary metric:** resolved, by the benchmark's official tests (all `FAIL_TO_PASS` pass, all `PASS_TO_PASS` still pass).
- **Secondary:** cost per task and per resolved task; tool calls and turns; p50/p95 wall-clock; terminal-state distribution; patch size and files changed; test-file modification attempts; sandbox failures.
- **Statistics:** 50 tasks gives roughly ±14 points at 95% on a proportion [calculation: 1.96·√(0.25/50)]. Use a paired test (McNemar) across configurations on the same tasks and report the discordant pairs. Repeat a 10-task subset three times to estimate run-to-run variance. Differences inside the noise are reported as "no detectable difference".
- **Human evaluation:** I review every resolved patch and a sample of unresolved ones for scope violations; "human acceptance" is reported as single-reviewer.
- **Failure taxonomy:** localisation miss, wrong fix, incomplete fix, regression, test misuse, loop/budget exhaustion, environment or dependency, harness error.
- **Reproducibility record:** dataset ID and revision SHA, instance ID list and sampling seed, harness version, image digests, model ID, prompts, tool schema hash, budgets, code commit, hardware.
- **Ship gate:** set after the pilot. No target resolved-rate is fixed in advance.

## H. Risks and fallbacks

| Risk | Mitigation | Fallback |
|---|---|---|
| Disk and compute | Cloud-backed evaluation; small sample | 25-instance sample, stated as such |
| Saturation hides scaffold effects | Cheaper model; Pro subset | Report cost and reliability as the primary outcomes |
| Scaffold does not beat bash-only | Plausible; publish it with analysis | Reframe around safety and budget control, which bash-only lacks |
| Contamination | Say so explicitly; add custom tasks | — |
| Cost overrun | Enforced caps, pilot first | Fewer configurations |
| False success | Only harness results count | — |
| Benchmark version drift (Pro V1/V2) | Pin config and revision | — |
| LangGraph resume semantics differ from the docs, or API drift | Toy-graph spike before building; pin `langgraph` and the checkpointer; keep framework calls inside `agent/graph.py` | Fall back to the plain loop in the original spec (same nodes as functions), losing only durable resume |

## I. What this project shows

- **Demonstrates:** agent control flow, sandboxing, cost control, honest benchmarking.
- **Weak if:** a prebuilt framework agent (`create_react_agent` or similar) wrapped around a shell on the host; a single headline number from a frontier model; no baseline. An explicitly authored LangGraph graph with custom tools, budgets and sandbox is not this.
- **Questions I need to answer:** Why is Verified a weak signal in 2026, and what did I do about it? What stops the agent editing tests to pass them? How does the run terminate, and what fraction ended in each state? What did the bash-only baseline do better? What does my 50-task interval allow me to claim? What did LangGraph give me, what did I have to work around, and what does a checkpoint cost per step?
- **Evidence:** traces, terminal-state table, paired comparison, patch examples including rejected ones, escape-attempt tests.
- **Claims needing experiments first:** every resolved-rate and every cost figure.

## J. Decision

- **MVP:** single-agent sandboxed loop, scored officially on a 50-instance Verified sample against mini-SWE-agent.
- **Deferred:** multi-agent, PR automation, multilingual.
- **Benchmarks:** Lite dev (bring-up) → Verified sample (comparability) → Pro V2 HARD-51 or sample (headroom) → custom tasks (behavioural).
- **Architecture:** LangGraph orchestrator with SQLite checkpointing + tool gateway + ephemeral container; rejected prebuilt framework agents, LangChain model and tool wrappers, multi-agent supervisors and host shell execution.
- **Primary metric:** paired difference in resolved rate versus bash-only at equal budget, with cost per resolved task.
- **Main blocker:** evaluation infrastructure (120 GB local, or unverified cloud allowances).
- **Why I'm building it:** highest signal for agent roles, but only if framed as a controlled comparison; as a score-chasing exercise it is no longer credible.

## Sources

- [SWE-bench dataset guide](https://github.com/SWE-bench/SWE-bench/blob/main/docs/guides/datasets.md) · [harness reference](https://github.com/SWE-bench/SWE-bench/blob/main/docs/reference/harness.md) · [SWE-bench Lite page](https://www.swebench.com/lite.html) · [Bash Only leaderboard](https://www.swebench.com/bash-only.html)
- [OpenAI: why we no longer evaluate SWE-bench Verified](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) · [coverage](https://aiweekly.co/alerts/openai-drops-swe-bench-verified-backs-pro-after-flaw-audit)
- [Vals.ai SWE-bench page](https://www.vals.ai/benchmarks/swebench) · [Simon Willison on the bash-only leaderboard](https://simonwillison.net/2026/Feb/19/swe-bench/)
- [SWE-bench Pro repository](https://github.com/scaleapi/SWE-bench_Pro-os) · [Scale Labs paper page](https://labs.scale.com/papers/swe-bench-pro)
- [Open-source coding agents overview](https://openalternative.co/compare/openhands/vs/swe-agent)
- [LangChain and LangGraph 1.0 announcement](https://blog.langchain.com/langchain-langgraph-1dot0) · [LangGraph durable execution](https://docs.langchain.com/oss/python/langgraph/durable-execution) · [interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts) · [SqliteSaver reference](https://reference.langchain.com/python/langgraph.checkpoint.sqlite/SqliteSaver) · [langgraph on PyPI](https://pypi.org/project/langgraph/)
- Job-posting samples (third-party, small): [standout.work](https://standout.work/blog/langchain-engineers-2026) · [logicstack.org](https://logicstack.org/blog/ai-engineer-roadmap-2026)

# Pilot notes

## Phase 0: harness sanity (2026-12-23, local Docker)

Host: WSL2 Ubuntu, Docker 29.7.2, 20 CPUs and 8.2 GB RAM allotted to Docker. swebench 5.0.2.
Dataset `SWE-bench/SWE-bench_Lite` at `b0dde1093fe417d83b7184254edf8199c1f0dff5`:
**300 test + 23 dev** rows, which settles the 534 versus 300+23 question for this snapshot.
`SWE-bench/SWE-bench_Verified` at `78f471bf655a3137b2e8a75af1501690ec009ec3`: 500 test rows.

| Instance (dev) | Gold patch | Empty patch |
|---|---|---|
| marshmallow-code__marshmallow-1343 | resolved | unresolved |
| marshmallow-code__marshmallow-1359 | resolved | unresolved |
| pvlib__pvlib-python-1707 | **unresolved** | unresolved |
| pydicom__pydicom-901 (run after the pvlib failure) | resolved | unresolved |

**The gold patch fails on pvlib-1707 in the current image, so the instance is excluded.**
(A patch that also replaced `np.Inf` might pass.) The gold patch applies cleanly, but the image ships NumPy 2.0.2 and the package still uses `np.Inf`, so it does not
import. The report shows `patch_successfully_applied: false` only because no test output could
be parsed, and `infra_failure` is `false`, so the harness does not flag it either.

**Consequence:** run `repopilot sanity` over every instance of a sample before measuring on it,
and report the instances that fail as excluded. Other pvlib instances may have the same fault;
they have not been checked.

## Time and disk

- First run, 3 instances, 2 workers, two images to pull: 129 s, disk +9 GB.
- One further instance, 1 worker, with its pull: 90 s, disk +4 GB.
- Instance images take 3.6 to 5.9 GB each, with some layers shared. The harness keeps them.
- **Extrapolation:** 50 instances is on the order of 150 to 200 GB if images are kept, against
  91 GB free on C:. Either remove images as each instance finishes or score on Modal.
  The Modal backend has not been tried and its price is unchecked.

## Scoring path check (scripted, not a result)

A scripted model added one comment line to marshmallow-1343 through `run_task` in the real
image, and `repopilot score` scored it: completed, unresolved, no harness errors. This exercises
the snapshot-based patch, predictions file, report path and result attachment. Its run directory,
`runs/scripted-check/`, must stay out of any results.

## Model trials and first run of all configurations (2026-12-23 and 24)

Lite dev tasks marshmallow-1343, marshmallow-1359 and pydicom-901, one run each, scored by the
official harness.

Choosing a model (tools only, before the tool-message changes in decisions 15 and 16):

| Model | Outcome |
|---|---|
| `qwen3:8b`, local Ollama, 32k context | 0/3, all patches empty |
| Nemotron 3.5 Super 120B, NVIDIA free API | resolved marshmallow-1343 |
| Nemotron 3 Ultra 550B, NVIDIA free API | marshmallow-1343 timed out at 30 minutes |

Kimi K3.1 Pro, MiniMax M3.1 Flash and Qwen4 35B gave no reply to a one-line request within four
minutes; GLM 5.3 Flash took 79 s. This was one occasion, on a free service.

All three configurations with Nemotron 3.5 Super:

| Task | B0 mini-swe-agent | B1 tools only | B2 plan and review |
|---|---|---|---|
| marshmallow-1343 | resolved | resolved | gave up (repeated call), no change |
| marshmallow-1359 | unresolved | unresolved | gave up (repeated call), no change |
| pydicom-901 | unresolved | unresolved | unresolved |

- The pydicom-901 cells for B1 and B2 are a rerun after a fault in `run_tests` argument handling
  was fixed (a list written as text had reached pytest as one selector). The other B1 and B2
  cells were run before that fix.
- The B2 review step ran in one of these runs (the pydicom-901 rerun) and raised no flags on a
  wrong patch.
- The baseline ran with the network off and the settings in `configs/b0_overrides.yaml`. No run of
  it hit a limit, so the empty-versus-partial patch question in `scripts/run_baseline.md` did not
  arise.
- The provider states no rate limits and may use prompts for training; its terms allow testing and
  evaluation only.
- Traced wall time came out about 8% shorter than the span of trace timestamps under WSL. The cause
  is unverified; check it before comparing times.

## Five-task pilot (2026-12-24)

Model: Nemotron 3.5 Super (NVIDIA free API). One run per task and configuration, 40-step limit,
only `submitted` runs scored with their patch (decision 17).

**Choosing the tasks** (`instances/pilot5.txt`): the Lite dev ids not used during development,
shuffled with seed 20261224, taking the first five that pass `repopilot sanity`.

- Excluded because the gold patch does not resolve them in the current image: pyvista-4315,
  pvlib-1154, pydicom-1139, pydicom-1413 (and pvlib-1707, see above).
- Two images failed to download on the first attempt and worked on the second; that looked like
  a gold failure until the logs were read.
- Three of the five tasks are from sqlfluff, so this is not a balanced sample.

| Task | B0 mini-swe-agent | B1 tools only | B2 plan and review |
|---|---|---|---|
| sqlfluff-2419 | resolved | resolved | resolved |
| pydicom-1694 | resolved | resolved | resolved |
| astroid-1268 | resolved | unresolved | gave up (repeated call) |
| sqlfluff-1763 | step limit | step limit | unresolved |
| sqlfluff-1517 | step limit | step limit | step limit |
| **Resolved** | **3/5** | **2/5** | **2/5** |
| Input tokens, total | 1,700,688 | 1,129,364 | 888,748 |
| Output tokens, total | 27,786 | 24,791 | 18,503 |

- One task separates the configurations, in one run each. This does not rank them.
- The 40-step limit stopped five of the fifteen runs, all on sqlfluff-1763 and 1517. The limit is
  not yet fixed for the main comparison.
- The empty-patch rule dropped one non-empty partial patch (B1, sqlfluff-1517).
- One model reply in that run took about 18 minutes. Slow replies can cause timeouts.
- `run_tests` output is noisy in two images, the same for all configurations: 50 tests of
  `test_dataset.py` in pydicom-1694 fail on the untouched code, and the full suite of
  sqlfluff-2419 stops at collection errors in the dbt plugin, though selected paths run.

## Step limit: 40 against 60 (2026-12-24)

sqlfluff-1763 and 1517 rerun once in each configuration with a 60-step limit:

| Task | B0 mini-swe-agent | B1 tools only | B2 plan and review |
|---|---|---|---|
| sqlfluff-1763 | submitted at step 56, unresolved | step limit, no change | submitted at step 46, unresolved |
| sqlfluff-1517 | step limit | gave up at step 41 (repeated call) | step limit |

- None of the six resolved. Two runs ended on their own past step 40, so the old limit would have
  cut them off; their patches were still wrong.
- The limit is 60 for the main comparison (decision 18).
- A single baseline run used up to 1,487,179 input tokens.
- The laptop entered standby during B1 sqlfluff-1517, which suspended the run for over an hour.
  Its wall time is not usable. Keep the machine awake during long runs.

## Not done yet

The 50-instance comparison has since run: see [results.md](results.md).

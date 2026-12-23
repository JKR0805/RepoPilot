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

## Not done yet

Baseline run, model pilot, cost and token profile, checkpoint overhead per step.

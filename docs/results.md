# Results: 50-instance sample

**This is a 50-instance sample with one run per task, plus repeats of ten tasks. It is not a
SWE-bench leaderboard result.** The tools were changed afterwards; version 2 was measured on 50 new
tasks in [results_v2.md](results_v2.md).

## Setup

- Tasks: `instances/verified_sample50_seed20261224.txt`, drawn from `SWE-bench/SWE-bench_Verified`
  at revision `78f471bf655a3137b2e8a75af1501690ec009ec3`, stratified by difficulty (decision 19).
  The official fix resolves all 50 and an empty patch resolves none, so no task is excluded.
- Model: Nemotron 3.5 Super 120B on NVIDIA's free API, the same in all three configurations.
- Configurations: B0 is mini-swe-agent 3.1.0 with a shell. B1 is RepoPilot with its fixed tools.
  B2 is B1 with a plan step and a deterministic review step.
- Code, prompts and limits at commit `b0efa4a`, unchanged throughout. 60 steps and 30 minutes a
  run. Only `submitted` runs have their patch scored (decision 17).
- Run on 2026-12-24 and 25, one run at a time, the three configurations one after another for each
  task, scored by the official harness. No run was lost to a model or container error.

## Outcome

| | B0 baseline | B1 tools only | B2 plan and review |
|---|---|---|---|
| Resolved | **31/50 (62%)** | **22/50 (44%)** | **15/50 (30%)** |
| 95% interval | 48% to 74% | 31% to 58% | 19% to 44% |
| Submitted | 43 | 28 | 18 |
| Resolved, of those submitted | 31/43 | 22/28 | 15/18 |
| Step limit | 7 | 13 | 12 |
| Gave up | 0 | 5 | 12 |
| Time limit (30 minutes) | 0 | 4 | 8 |
| Median steps | 29.5 | 30.5 | 25 |
| Mean input tokens per run | 564k | 309k | 288k |

Paired comparisons on the same 50 tasks (McNemar):

| Pair | Only the first resolved | Only the second resolved | p |
|---|---|---|---|
| B0 and B1 | 13 | 4 | 0.049 |
| B1 and B2 | 10 | 3 | 0.092 |
| B0 and B2 | 16 | 0 | < 0.001 |

- **B0 did better than B2.** That difference is clear.
- **B0 against B1 is borderline.** 0.049 does not survive a correction for three comparisons.
- **B1 against B2 is not established.** These data do not show that planning and review hurt.
- These are single runs. Ten of the tasks were repeated, see [Repeats](#repeats).

## What was behind the unfinished runs

Most tasks that only B0 resolved ended unfinished in the other configuration: 11 of 13 against B1
and 14 of 16 against B2. Submitted runs are a self-selected group, so their higher success rate
describes where the gap is and does not prove its cause.

- **Gave up.** All 17 ended on the rule that stops a run after three identical tool calls in a row,
  each time three identical `run_tests` calls. The baseline has no such rule.
- **Time limit.** The time went into test runs, not into waiting for the model: tests took about 95%
  of the wall time of these runs. An empty selector list runs the whole suite, which can take the
  full 600-second test limit.
- **Django test names.** The `run_tests` description does not say what a selector looks like, and
  Django wants module labels. Of 105 Django calls written as file paths, 2 passed. Of 104 written
  with a `tests.` prefix, 9 passed. Of 97 plain labels, 66 passed. The wrong forms mostly stopped
  at import or label errors. The check before these runs used a label typed by hand, so it did not
  catch this.

The losses are not concentrated in Django (5 of the 13 and 5 of the 16, where Django is 22 of the
50 tasks), so the naming fault alone does not explain the gap. Whether fixing any of these would
close it has not been tested. A changed tool is a new configuration, and its results on these 50
tasks would be tuned after seeing them.

Each unresolved run is labelled in [failures.md](failures.md).

## Repeats

Ten of the 50 tasks were run three more times in each configuration, 90 runs, on 2026-12-25 and 26
with the same code, prompts and limits. The list is
`instances/verified_repeat10_seed20261224.txt`, drawn from the 50 with the same seed and stratified
by difficulty. No run was lost to a model or container error. One was cut off by a laptop restart
before it had a result, and was started again from scratch.

Resolved, out of 10:

| | Main run | Pass 1 | Pass 2 | Pass 3 |
|---|---|---|---|---|
| B0 baseline | 5 | 6 | 4 | 6 |
| B1 tools only | 6 | 5 | 5 | 5 |
| B2 plan and review | 5 | 5 | 5 | 5 |

Repeats resolved for each task, with the main run in brackets:

| Task | B0 | B1 | B2 |
|---|---|---|---|
| django__django-11099 | 3/3 (yes) | 3/3 (yes) | 3/3 (yes) |
| django__django-12325 | 0/3 (no) | 0/3 (no) | 0/3 (no) |
| django__django-14855 | 3/3 (yes) | 3/3 (yes) | 3/3 (yes) |
| django__django-16116 | 2/3 (yes) | 3/3 (yes) | 3/3 (yes) |
| matplotlib__matplotlib-23412 | 3/3 (yes) | 3/3 (yes) | 3/3 (yes) |
| pydata__xarray-4687 | 0/3 (no) | 0/3 (no) | 0/3 (no) |
| pydata__xarray-6599 | 0/3 (no) | 0/3 (no) | 0/3 (no) |
| scikit-learn__scikit-learn-13124 | 2/3 (no) | 0/3 (yes) | 0/3 (no) |
| sphinx-doc__sphinx-8269 | 3/3 (yes) | 3/3 (yes) | 3/3 (yes) |
| sympy__sympy-22080 | 0/3 (no) | 0/3 (no) | 0/3 (no) |

- **Outcomes were mostly stable.** Across the three passes, two of the 30 task and configuration
  pairs changed outcome, both in B0. Counting the main run as well, B1 on scikit-learn-13124 is a
  third: resolved there, then failed three times.
- **This probably understates the variation.** Four of the ten tasks were resolved every time and
  four never, in all three configurations. Tasks of middling difficulty probably vary more, and few were
  drawn.
- **The repeats do not confirm the ranking.** The three configurations are nearly level on these ten
  tasks, in the main run too. The gap in the 50-task table still rests on one run per task.

The repeats are not pooled into the table or the tests above.

## Changes left by unfinished runs

Unfinished runs score as empty patches (decision 17). In 21 of them, B1 or B2 had already changed a
file that the official fix changes. Those changes were scored afterwards with the official harness:

| | Changes scored | Resolve the task | Published score | Score with these counted |
|---|---|---|---|---|
| B1 tools only | 8 | 3 | 22/50 | 25/50 |
| B2 plan and review | 13 | 7 | 15/50 | 22/50 |

So in 10 runs the fix was there and was never submitted. This is a diagnostic and the published
scores stand. The last column is not a fair comparison with B0's 31, because the baseline saves no
change from an unfinished run, so its seven could not be checked.

The B0 patch for matplotlib-20859, scored as unresolved because of one unrelated failing test,
passed all three times it was scored again. That failure was probably a flaky test. The official
score stays at 31.

## Limits of the comparison

- The baseline differs in more than the tools: one command timeout against separate tool and test
  timeouts, no input-token or repeated-call limit, and a container that keeps its capabilities
  (see `scripts/run_baseline.md`).
- **B1 and B2 saw less of their own history than B0** (found on 2026-12-28, after both comparisons). The
  baseline sends the model's reasoning back to it at every step. RepoPilot dropped it, and 2,113 of the
  3,395 B1 and B2 turns had no other text. RepoPilot also blanked all but the last 12 tool results, which
  affected 86 of the 100 runs. The baseline kept everything, and its largest prompt was 59k tokens. So
  the gap to B0 is not only fixed tools against a shell. How much of it this explains has not been
  measured.
- **B2 hardly tested planning and review.** The plan request got no visible text in the first turn in 46
  of 50 runs. The review ran in 19 runs, and the only thing it ever flagged was an empty patch, in 4.
- In four tasks some tests fail on untouched code (decision 19 and the note under it).
- The provider states no rate limits and may use prompts for training.

## By task

| Task | B0 baseline | B1 tools only | B2 plan and review |
|---|---|---|---|
| astropy__astropy-12907 | **resolved** | gave up | **resolved** |
| astropy__astropy-13033 | unresolved | unresolved | gave up |
| django__django-10973 | **resolved** | **resolved** | **resolved** |
| django__django-11099 | **resolved** | **resolved** | **resolved** |
| django__django-11133 | **resolved** | gave up | **resolved** |
| django__django-11211 | **resolved** | step limit | unresolved |
| django__django-11555 | **resolved** | **resolved** | step limit |
| django__django-11815 | **resolved** | gave up | **resolved** |
| django__django-12325 | unresolved | step limit | gave up |
| django__django-12741 | **resolved** | **resolved** | **resolved** |
| django__django-13023 | **resolved** | unresolved | unresolved |
| django__django-13033 | step limit | step limit | step limit |
| django__django-13089 | **resolved** | **resolved** | **resolved** |
| django__django-13346 | unresolved | step limit | step limit |
| django__django-13417 | **resolved** | step limit | step limit |
| django__django-14122 | **resolved** | **resolved** | step limit |
| django__django-14140 | unresolved | unresolved | gave up |
| django__django-14376 | unresolved | unresolved | unresolved |
| django__django-14500 | unresolved | **resolved** | step limit |
| django__django-14855 | **resolved** | **resolved** | **resolved** |
| django__django-16032 | step limit | step limit | step limit |
| django__django-16100 | unresolved | **resolved** | gave up |
| django__django-16116 | **resolved** | **resolved** | **resolved** |
| django__django-16938 | unresolved | step limit | step limit |
| matplotlib__matplotlib-20859 | unresolved | **resolved** | gave up |
| matplotlib__matplotlib-23412 | **resolved** | **resolved** | **resolved** |
| matplotlib__matplotlib-24026 | **resolved** | **resolved** | gave up |
| psf__requests-2931 | **resolved** | **resolved** | **resolved** |
| psf__requests-5414 | **resolved** | step limit | gave up |
| pydata__xarray-3993 | **resolved** | **resolved** | step limit |
| pydata__xarray-4687 | step limit | step limit | gave up |
| pydata__xarray-6599 | step limit | gave up | gave up |
| pytest-dev__pytest-7236 | **resolved** | step limit | step limit |
| pytest-dev__pytest-7982 | **resolved** | **resolved** | **resolved** |
| scikit-learn__scikit-learn-10844 | **resolved** | **resolved** | **resolved** |
| scikit-learn__scikit-learn-13124 | unresolved | **resolved** | time limit |
| scikit-learn__scikit-learn-13142 | **resolved** | **resolved** | time limit |
| scikit-learn__scikit-learn-25102 | **resolved** | time limit | time limit |
| sphinx-doc__sphinx-11445 | step limit | step limit | step limit |
| sphinx-doc__sphinx-7462 | unresolved | unresolved | gave up |
| sphinx-doc__sphinx-8269 | **resolved** | **resolved** | **resolved** |
| sphinx-doc__sphinx-8621 | **resolved** | unresolved | step limit |
| sphinx-doc__sphinx-9711 | **resolved** | **resolved** | **resolved** |
| sympy__sympy-13551 | **resolved** | time limit | gave up |
| sympy__sympy-14248 | step limit | time limit | gave up |
| sympy__sympy-14711 | **resolved** | **resolved** | time limit |
| sympy__sympy-15349 | **resolved** | time limit | time limit |
| sympy__sympy-21930 | unresolved | step limit | time limit |
| sympy__sympy-22080 | step limit | gave up | time limit |
| sympy__sympy-23413 | **resolved** | step limit | time limit |

## Not done yet

Checkpoint overhead per step.

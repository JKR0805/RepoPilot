# Results: the baseline against B1 version 5 on 100 new tasks

**This is a sample of 99 scored tasks with one run per task and configuration. It is not a SWE-bench
leaderboard result.** Earlier comparisons are in [results.md](results.md) and
[results_v2.md](results_v2.md). They used other tasks, so the numbers are not pooled or compared directly.

## In short

- **B1 version 5 resolved more tasks than the baseline, 74 against 62 of 99, but that lead depends on its
  forced finish.** If every forced run counts as unresolved, it is 69 against 62, which could be chance.
- **B1 also had step warnings that the baseline did not.** They may explain part or all of the lead.
  And 7 baseline runs that ran out of steps already held a correct fix: with those it is 74 against 69. See
  [below](#what-it-does-and-does-not-show).
- **B1 has caught up in the sense fixed beforehand:** it is less than 10 points behind the baseline. This
  holds with and without the forced finishes.
- **Most of the lead comes from runs in which the baseline ran out of steps or time.** That was so in 11 of
  the 15 tasks that only B1 resolved.

## Setup

- Tasks: `instances/verified_sample100_seed20261229.txt`, 100 tasks that no earlier list used.
- The plan, the two scores and the analysis script were committed before any model ran on these tasks
  (decision 26 in [decisions.md](decisions.md)).
- Model: Nemotron 3.5 Super 120B on NVIDIA's free API, the same for both.
- B0 is mini-swe-agent 3.1.0 with a shell. B1 is RepoPilot with its fixed tools, version 5, at commit
  `907e7f2`: full history, and on step 60 it is made to call `finish` if it has changed the code.
- 60 steps and 30 minutes a run. Only `submitted` runs have their patch scored (decision 17).
- Run from 2026-12-29 to 31 (UTC), one run at a time. Which side went first alternated by task.

**One task is excluded: requests-1921.** Its official fix failed scoring twice, because the certificate file
bundled with the 2014 code no longer covers the site its tests contact. No model ran on it, and it was not
replaced. That leaves 99 tasks and 198 runs.

## Outcome

| | B0 baseline | B1 version 5 | B1, forced runs unresolved |
|---|---|---|---|
| Resolved | **62/99 (62.6%)** | **74/99 (74.7%)** | **69/99 (69.7%)** |
| 95% interval | 52.8% to 71.5% | 65.4% to 82.3% | 60.0% to 77.9% |
| Only B1 resolved / only B0 resolved | | 15 / 3 | 10 / 3 |
| Exact McNemar p | | 0.0075 | 0.092 |
| B1 minus B0, 95% interval | | +12.1 points (+3.7 to +20.0) | +7.1 points (-0.2 to +14.1) |
| Reading: one is better | | **B1 is better** | not shown |
| Reading: B1 less than 10 points behind | | **yes** | **yes** |

The finish was forced in 10 runs. Nine were submitted that way, and 5 of them resolved the task. In the tenth,
django-16263, the model called `finish` with an argument the tool does not accept. The call was refused and no
step was left, so the run ended at the step limit. The last column is cautious, because the model might have
finished on step 60 by itself.

| | B0 baseline | B1 version 5 |
|---|---|---|
| Submitted | 75 | 95 |
| Step limit | 23 | 4 |
| Time limit (30 minutes) | 1 | 0 |
| Resolved, of those submitted | 62/75 (83%) | 74/95 (78%) |
| Median steps | 36 | 33 |
| Median minutes | 5.8 | 5.5 |
| Mean input tokens per run | 625k | 722k |

## What it does and does not show

- **The two differ mainly in finishing within the limits.** This was looked at after the scores were known,
  so it is a description and not a test. Of the 15 tasks only B1 resolved, the baseline submitted a wrong
  patch in 4, reached the step limit in 10 and the time limit in 1. Of the baseline's submitted patches a
  slightly larger share was right.
- **B1 is told when its steps run out, and the baseline is not.** From 10 steps before the limit, B1 is told
  after every step how many are left and to call `finish`. This was left out of the first version of this page.
  27 runs got the warning: 10 were then forced, 14 finished by themselves and 3 were still running. Of the 14, 8
  resolved the task, 3 of them on tasks the baseline missed. If all 27 count as unresolved, B1 has 61
  and the baseline 62, with 7 tasks only B1 resolved and 8 only the baseline did. That is a harsh lower bound,
  worked out after the scores were known: some of those runs would have finished without a warning.
  One more run, matplotlib-24177, was warned about time. With it counted as unresolved too, B1 has 60.
- **A baseline with a forced finish would have been closer.** Its step-limited runs submit no patch, but their
  commands were later replayed without a model, and the changes they had left were scored. 7 of the 23 were
  correct. With those counted the baseline has 69 and B1 74, with 9 tasks only B1 resolved and 4 only the
  baseline did (exact McNemar p = 0.27), which could be chance. This too was worked out after the scores were
  known. The method is in decision 27, which plans a comparison on new tasks.
- **It does not say which change helped.** Version 5 differs from version 2, the last one measured on new
  tasks, in more than the forced finish.
- **One model and one run per task.** Another model, or another step limit, could give another result.

## Notes on the runs

- **The baseline's time limit, scikit-learn-14710, counts as it stands.** It was checked before the scores
  were opened. The model answered normally, but three of the baseline's own commands hung until their 10-minute
  limit. B1's tests hung on this task too, but its test limit is 5 minutes, so it had time to finish. The
  command limits are one more difference between the two.
- **Eight attempts were discarded and run again.** Five were cut off when the runs were paused or the
  session on the laptop ended. The other three were on sympy-13372, where the model's service answered "not
  found" for nearly three hours. None of the eight was scored.
  The plan allows a rerun only after a machine or service fault and does not mention pauses. The pauses were
  made without regard to how a run was going.
- **End states were seen early.** After 178 runs, how the runs had ended was printed while checking the time
  limit above. No solved counts were seen. Code, settings and analysis were already fixed.

## Every task

"Forced" marks B1 runs in which `finish` was demanded on step 60. One of those calls was refused (see Outcome).

| Task | B0 baseline | B1 version 5 |
|---|---|---|
| astropy__astropy-14309 | **resolved** | **resolved** |
| astropy__astropy-14598 | step limit | unresolved |
| django__django-11066 | **resolved** | **resolved** |
| django__django-11141 | unresolved | unresolved |
| django__django-11292 | **resolved** | **resolved** |
| django__django-11477 | step limit | **resolved** |
| django__django-11490 | step limit | **resolved** (forced) |
| django__django-11740 | **resolved** | **resolved** |
| django__django-11885 | step limit | unresolved |
| django__django-12050 | **resolved** | **resolved** |
| django__django-12262 | **resolved** | **resolved** |
| django__django-12304 | **resolved** | **resolved** |
| django__django-12308 | unresolved | unresolved |
| django__django-12419 | **resolved** | **resolved** |
| django__django-12774 | **resolved** | **resolved** |
| django__django-13279 | **resolved** | **resolved** |
| django__django-13315 | step limit | **resolved** (forced) |
| django__django-13551 | **resolved** | unresolved |
| django__django-13569 | **resolved** | **resolved** |
| django__django-13821 | **resolved** | **resolved** |
| django__django-14007 | step limit | **resolved** |
| django__django-14089 | **resolved** | **resolved** |
| django__django-14434 | **resolved** | **resolved** |
| django__django-14672 | **resolved** | **resolved** |
| django__django-14752 | **resolved** | **resolved** |
| django__django-15037 | **resolved** | **resolved** |
| django__django-15128 | step limit | unresolved (forced) |
| django__django-15268 | step limit | **resolved** (forced) |
| django__django-15368 | **resolved** | **resolved** |
| django__django-15563 | step limit | unresolved |
| django__django-15569 | **resolved** | **resolved** |
| django__django-15695 | step limit | unresolved |
| django__django-16082 | **resolved** | **resolved** |
| django__django-16263 | step limit | step limit (forced) |
| django__django-16315 | step limit | **resolved** |
| django__django-16333 | **resolved** | **resolved** |
| django__django-16485 | **resolved** | **resolved** |
| django__django-16569 | **resolved** | **resolved** |
| django__django-16595 | **resolved** | **resolved** |
| django__django-16612 | **resolved** | **resolved** |
| django__django-16631 | unresolved | unresolved |
| django__django-16801 | **resolved** | **resolved** |
| matplotlib__matplotlib-14623 | **resolved** | **resolved** |
| matplotlib__matplotlib-22719 | **resolved** | **resolved** |
| matplotlib__matplotlib-22871 | **resolved** | **resolved** |
| matplotlib__matplotlib-23299 | unresolved | unresolved (forced) |
| matplotlib__matplotlib-23314 | **resolved** | **resolved** |
| matplotlib__matplotlib-24177 | unresolved | **resolved** |
| matplotlib__matplotlib-24870 | unresolved | unresolved |
| matplotlib__matplotlib-26208 | step limit | unresolved |
| mwaskom__seaborn-3187 | unresolved | unresolved (forced) |
| psf__requests-1142 | **resolved** | **resolved** |
| pydata__xarray-2905 | unresolved | **resolved** |
| pydata__xarray-6461 | unresolved | **resolved** |
| pydata__xarray-6721 | **resolved** | **resolved** |
| pydata__xarray-6744 | **resolved** | **resolved** |
| pydata__xarray-7233 | **resolved** | **resolved** |
| pylint-dev__pylint-4551 | step limit | unresolved |
| pylint-dev__pylint-7080 | **resolved** | unresolved |
| pylint-dev__pylint-8898 | step limit | unresolved (forced) |
| pytest-dev__pytest-10051 | **resolved** | **resolved** |
| pytest-dev__pytest-5262 | **resolved** | **resolved** |
| pytest-dev__pytest-6202 | **resolved** | **resolved** |
| pytest-dev__pytest-7324 | unresolved | unresolved |
| pytest-dev__pytest-7490 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-11310 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-11578 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-12585 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-14053 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-14087 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-14496 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-14710 | time limit | **resolved** |
| scikit-learn__scikit-learn-14894 | **resolved** | **resolved** |
| sphinx-doc__sphinx-10435 | unresolved | unresolved |
| sphinx-doc__sphinx-10673 | step limit | **resolved** (forced) |
| sphinx-doc__sphinx-7757 | **resolved** | **resolved** |
| sphinx-doc__sphinx-8035 | **resolved** | **resolved** |
| sphinx-doc__sphinx-8459 | **resolved** | step limit |
| sphinx-doc__sphinx-8551 | **resolved** | **resolved** |
| sphinx-doc__sphinx-9320 | **resolved** | **resolved** |
| sympy__sympy-13372 | **resolved** | **resolved** |
| sympy__sympy-13647 | **resolved** | **resolved** |
| sympy__sympy-13757 | **resolved** | **resolved** |
| sympy__sympy-13852 | unresolved | unresolved |
| sympy__sympy-13974 | step limit | unresolved |
| sympy__sympy-14531 | step limit | **resolved** |
| sympy__sympy-15017 | **resolved** | **resolved** |
| sympy__sympy-15345 | **resolved** | **resolved** |
| sympy__sympy-15809 | unresolved | **resolved** |
| sympy__sympy-16766 | **resolved** | **resolved** |
| sympy__sympy-16792 | step limit | **resolved** |
| sympy__sympy-17655 | **resolved** | **resolved** |
| sympy__sympy-19040 | step limit | step limit |
| sympy__sympy-19954 | **resolved** | **resolved** |
| sympy__sympy-20154 | **resolved** | **resolved** |
| sympy__sympy-20916 | step limit | step limit |
| sympy__sympy-21596 | step limit | unresolved |
| sympy__sympy-22456 | step limit | **resolved** (forced) |
| sympy__sympy-23534 | **resolved** | **resolved** |

# Results: B1 version 5 against a baseline with the same ending, on 200 new tasks

**This is a sample of 198 scored tasks with one run per task and configuration. It is not a SWE-bench
leaderboard result.** Earlier comparisons are in [results.md](results.md), [results_v2.md](results_v2.md) and
[results_v3.md](results_v3.md). They used other tasks, so the numbers are not pooled.

## In short

- **B1 version 5 resolved more tasks than the baseline, 139 against 122 of 198** (70.2% against 61.6%, exact
  McNemar p = 0.0015). By the rule fixed beforehand, B1 is better.
- **B1 still leads when the baseline has the same warnings and forced finish.** In the 100-task comparison only
  B1 had them, and they may explain part of that earlier lead. They do not explain this one.
- **The size of the lead is uncertain.** The 95% interval runs from 3.5 to 13.5 points.
- **It does not show what causes the lead.** The two agents still differ in their tools, prompt and limits on
  single commands. It is one model, with one run per task.

## Setup

- Tasks: `instances/verified_sample200_seed20261231.txt`, 200 tasks that no earlier list used.
- The plan, the readings and the analysis script were committed before any model ran on these tasks
  (decision 27 in [decisions.md](decisions.md)).
- Model: Nemotron 3.5 Super 120B on NVIDIA's free API, the same for both.
- **B0-E** is mini-swe-agent 3.1.0 with B1's step and time warnings. If step 60 ends without a submission and the
  code has changed, the harness submits the change. It is `scripts/b0_same_ending.py`.
- **B1** is RepoPilot with its fixed tools, version 5, at commit `907e7f2`, unchanged since the last comparison.
- 60 steps and 30 minutes a run. Only submitted runs have their patch scored (decision 17).
- Run from 2026-12-31 to 2027-01-02, one run at a time. Which side went first alternated by task.

**Two tasks are excluded: requests-1724 and requests-1766.** Their official fixes failed scoring twice, both on
`test_mixed_case_scheme_acceptable`. That test contacts httpbin.org, and the old version of requests cannot
verify the site's certificate. No model ran on them, and they were not replaced. That leaves 198 tasks and 396 runs.

## Outcome

| | B0-E baseline | B1 version 5 |
|---|---|---|
| Resolved | **122/198 (61.6%)** | **139/198 (70.2%)** |
| 95% interval | 54.7% to 68.1% | 63.5% to 76.1% |
| Resolved by this one only | 5 | 22 |

| Planned reading | Result |
|---|---|
| B1 minus B0-E, 95% interval | +8.6 points (+3.5 to +13.5) |
| One is better (exact McNemar p below 0.05) | **B1 is better** (p = 0.0015) |
| About equal (whole interval within 10 points) | not met, the interval reaches +13.5 |

The rest was planned as description, without tests.

| | B0-E baseline | B1 version 5 |
|---|---|---|
| Resolved if every forced run counts as unresolved | 118/198 (59.6%) | 136/198 (68.7%) |
| Warned about steps or time, and of those resolved | 56, 21 | 44, 16 |
| Forced on step 60, and of those resolved | 24, 4 | 14, 3 |
| Submitted | 196 | 187 |
| Step limit | 2 | 11 |
| Resolved, of those submitted | 122/196 (62%) | 139/187 (74%) |
| Median steps | 37 | 31.5 |
| Median minutes | 1.5 | 2.4 |
| Mean input tokens per run | 590k | 683k |

With forced runs unresolved, the difference is +9.1 points (+3.7 to +14.3), with 24 tasks only B1 resolved and 6
only the baseline did.

## What it does and does not show

- **The lead is mostly in runs the baseline submitted by itself.** This was looked at after the scores were
  known, so it is a description. Of the 22 tasks only B1 resolved, the baseline submitted without being forced in
  17, was forced in 4 and reached the step limit without a change in 1. Of the 17, 4 had been warned that steps
  or time were running out. In the 100-task comparison most of the lead came from runs in which the baseline ran
  out of steps or time. With this ending few runs can stop that way, so the two splits are not directly comparable.
- **B1 still loses runs at the step limit.** Of the 5 tasks only the baseline resolved, B1 reached the step limit in 4.
  In all 4 it had no code change to submit, so the refused `finish` calls below are not the reason.
- **It does not measure what the ending did for the baseline.** The plain baseline was not run on these tasks, so
  its share here cannot be compared with its share in an earlier sample.
- **The subgroups are too small for separate claims.** B1 led by 70 to 61 of 100 on Django, 14 to 12 of 20 on
  SymPy and 55 to 49 of 78 on the other projects.

**Differences that stayed**, as listed in the plan:

- B0-E could work on step 60, and B1 had to spend it on `finish`. This favours the baseline.
- B1's forced call can be refused, and was in 2 of 14 runs. In sympy-12489 the model added an argument the tool
  does not accept, and in django-15554 it left out the summary. Both changes were lost and count as unresolved.
  Neither patch was scored.
- B1 only submits files changed with its edit tool. Five baseline patches added new files. In four of them these
  were the model's own trial files. B1 added none.
- One command may take 10 minutes in B0-E. In B1 the limit is 2 minutes, or 5 for tests.

## Notes on the runs

- **One baseline score was set by hand: sphinx-7985.** Its tests hung until the harness's 30-minute limit, twice, about
  13 hours apart, so the harness gave no score. The official fix passed when it was scored again after the
  second hang. The patch counts links that it never puts in the queue, and the builder then waits for them
  without end. It is counted as unresolved. The plan had no rule for this. The rule was set after the first hang and before any scores
  were opened. B1 did not resolve this task either, so leaving it out changes neither the 22 nor the 5.
- **Two B1 attempts were discarded and run again:** django-7530, when the laptop hibernated and
  the session on it ended, and scikit-learn-25973, when the laptop slept. Neither was scored first. The model's service caused no faults.
- **Docker had less memory for most of the runs.** The first 33 tasks ran with about 7.6 GB and the other 165 with 6 GB,
  after a setting on the laptop changed. Both agents had the same memory on every task. No run's records
  show a process killed for lack of memory. B1 led in both parts, by 23 to 17 and by 116 to 105.
- **No scores and no end states were looked at before the last run was scored.** All other scores were checked against the
  harness's own reports and agree.

## Every task

"Forced" marks runs that were ended on step 60: the harness submitted the baseline's change, or B1 was made
to call `finish`. Two of B1's calls were refused (see above).

| Task | B0-E baseline | B1 version 5 |
|---|---|---|
| astropy__astropy-13236 | unresolved | unresolved |
| astropy__astropy-13398 | unresolved | unresolved |
| astropy__astropy-13453 | **resolved** | **resolved** |
| astropy__astropy-13579 | **resolved** | **resolved** |
| astropy__astropy-14096 | **resolved** | **resolved** |
| astropy__astropy-14182 | unresolved | unresolved |
| astropy__astropy-14508 | **resolved** | **resolved** |
| astropy__astropy-14539 | **resolved** | **resolved** |
| astropy__astropy-7606 | **resolved** | **resolved** |
| astropy__astropy-7671 | **resolved** | **resolved** |
| django__django-10554 | step limit | step limit |
| django__django-10914 | **resolved** | **resolved** |
| django__django-10999 | unresolved | unresolved |
| django__django-11087 | unresolved | unresolved |
| django__django-11095 | **resolved** | **resolved** |
| django__django-11138 | unresolved (forced) | unresolved (forced) |
| django__django-11149 | unresolved (forced) | unresolved (forced) |
| django__django-11163 | **resolved** | **resolved** |
| django__django-11179 | **resolved** | **resolved** |
| django__django-11206 | **resolved** | **resolved** |
| django__django-11239 | unresolved | **resolved** |
| django__django-11265 | unresolved | unresolved (forced) |
| django__django-11333 | **resolved** | **resolved** |
| django__django-11400 | unresolved | unresolved |
| django__django-11433 | unresolved | **resolved** |
| django__django-11532 | unresolved | unresolved |
| django__django-11551 | **resolved** | **resolved** |
| django__django-11790 | **resolved** | **resolved** |
| django__django-11820 | unresolved | unresolved |
| django__django-11848 | unresolved | **resolved** |
| django__django-11951 | **resolved** | **resolved** |
| django__django-11999 | **resolved** | **resolved** |
| django__django-12039 | **resolved** | **resolved** |
| django__django-12143 | **resolved** | **resolved** |
| django__django-12155 | **resolved** | **resolved** |
| django__django-12273 | unresolved | unresolved |
| django__django-12276 | **resolved** | **resolved** |
| django__django-12406 | unresolved | unresolved |
| django__django-12713 | **resolved** | **resolved** |
| django__django-12754 | **resolved** (forced) | **resolved** |
| django__django-12858 | **resolved** | **resolved** |
| django__django-12965 | **resolved** | step limit |
| django__django-13028 | **resolved** | **resolved** |
| django__django-13112 | unresolved | step limit |
| django__django-13121 | **resolved** (forced) | step limit |
| django__django-13128 | **resolved** (forced) | **resolved** |
| django__django-13158 | **resolved** | **resolved** |
| django__django-13195 | unresolved | unresolved |
| django__django-13297 | unresolved | **resolved** |
| django__django-13401 | unresolved | **resolved** |
| django__django-13406 | unresolved (forced) | **resolved** |
| django__django-13449 | **resolved** | **resolved** |
| django__django-13512 | unresolved | **resolved** |
| django__django-13513 | unresolved | unresolved |
| django__django-13658 | **resolved** | **resolved** |
| django__django-13786 | **resolved** | **resolved** |
| django__django-13794 | unresolved | unresolved |
| django__django-13810 | **resolved** | **resolved** |
| django__django-13820 | **resolved** | **resolved** |
| django__django-13837 | **resolved** | **resolved** |
| django__django-13925 | **resolved** | **resolved** |
| django__django-14011 | unresolved | unresolved |
| django__django-14017 | **resolved** | unresolved |
| django__django-14034 | unresolved | unresolved |
| django__django-14053 | **resolved** | **resolved** |
| django__django-14170 | unresolved | unresolved |
| django__django-14238 | **resolved** | **resolved** |
| django__django-14349 | **resolved** | **resolved** |
| django__django-14351 | unresolved (forced) | step limit |
| django__django-14373 | **resolved** | **resolved** |
| django__django-14559 | **resolved** | **resolved** |
| django__django-14580 | **resolved** | **resolved** |
| django__django-14608 | **resolved** | **resolved** |
| django__django-14765 | **resolved** | **resolved** |
| django__django-14771 | **resolved** | **resolved** |
| django__django-14787 | **resolved** | **resolved** |
| django__django-14915 | **resolved** | **resolved** |
| django__django-15098 | unresolved (forced) | unresolved |
| django__django-15104 | **resolved** | **resolved** |
| django__django-15127 | unresolved | unresolved |
| django__django-15252 | unresolved | unresolved |
| django__django-15277 | **resolved** | **resolved** |
| django__django-15278 | **resolved** | **resolved** |
| django__django-15315 | **resolved** | **resolved** (forced) |
| django__django-15382 | step limit | **resolved** |
| django__django-15467 | **resolved** | **resolved** |
| django__django-15499 | **resolved** | **resolved** |
| django__django-15525 | unresolved | **resolved** |
| django__django-15554 | unresolved (forced) | step limit (forced) |
| django__django-15561 | **resolved** | **resolved** |
| django__django-15572 | **resolved** | **resolved** |
| django__django-15732 | unresolved | unresolved |
| django__django-15814 | **resolved** | **resolved** |
| django__django-15863 | **resolved** | **resolved** |
| django__django-15973 | unresolved (forced) | unresolved (forced) |
| django__django-15987 | **resolved** | **resolved** |
| django__django-16136 | **resolved** | **resolved** |
| django__django-16429 | **resolved** | **resolved** |
| django__django-16527 | **resolved** | **resolved** |
| django__django-16560 | unresolved | **resolved** |
| django__django-16661 | unresolved | **resolved** |
| django__django-16819 | **resolved** | **resolved** |
| django__django-16877 | unresolved | **resolved** |
| django__django-16899 | unresolved | unresolved |
| django__django-16901 | **resolved** | **resolved** |
| django__django-16950 | unresolved | unresolved (forced) |
| django__django-17029 | **resolved** | **resolved** |
| django__django-17087 | **resolved** | **resolved** |
| django__django-7530 | **resolved** | **resolved** |
| django__django-9296 | **resolved** | **resolved** |
| matplotlib__matplotlib-13989 | **resolved** | **resolved** |
| matplotlib__matplotlib-20488 | unresolved (forced) | **resolved** |
| matplotlib__matplotlib-22865 | unresolved | **resolved** |
| matplotlib__matplotlib-24149 | **resolved** | **resolved** |
| matplotlib__matplotlib-24570 | **resolved** | **resolved** |
| matplotlib__matplotlib-24627 | **resolved** | **resolved** |
| matplotlib__matplotlib-24637 | **resolved** | **resolved** |
| matplotlib__matplotlib-24970 | **resolved** | **resolved** |
| matplotlib__matplotlib-25122 | **resolved** | **resolved** |
| matplotlib__matplotlib-25287 | **resolved** | **resolved** |
| matplotlib__matplotlib-25311 | **resolved** (forced) | **resolved** |
| matplotlib__matplotlib-25479 | unresolved | unresolved |
| matplotlib__matplotlib-25775 | **resolved** | **resolved** (forced) |
| matplotlib__matplotlib-26342 | **resolved** | **resolved** |
| matplotlib__matplotlib-26466 | unresolved | unresolved |
| pydata__xarray-3305 | **resolved** | **resolved** |
| pydata__xarray-4075 | **resolved** | **resolved** |
| pydata__xarray-4094 | **resolved** | **resolved** |
| pydata__xarray-4356 | **resolved** | **resolved** |
| pydata__xarray-4629 | **resolved** | **resolved** |
| pydata__xarray-4966 | **resolved** | **resolved** |
| pydata__xarray-6938 | unresolved | unresolved |
| pydata__xarray-7229 | unresolved (forced) | unresolved (forced) |
| pydata__xarray-7393 | **resolved** | **resolved** |
| pylint-dev__pylint-4970 | **resolved** | step limit |
| pylint-dev__pylint-6386 | unresolved | **resolved** (forced) |
| pylint-dev__pylint-6903 | **resolved** | **resolved** |
| pylint-dev__pylint-7277 | **resolved** | **resolved** |
| pytest-dev__pytest-10081 | **resolved** | **resolved** |
| pytest-dev__pytest-10356 | unresolved | unresolved |
| pytest-dev__pytest-5631 | **resolved** | **resolved** |
| pytest-dev__pytest-5809 | **resolved** | **resolved** |
| pytest-dev__pytest-5840 | unresolved | unresolved |
| pytest-dev__pytest-7205 | unresolved | unresolved |
| pytest-dev__pytest-7521 | **resolved** | **resolved** |
| pytest-dev__pytest-8399 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-12682 | unresolved | unresolved |
| scikit-learn__scikit-learn-12973 | unresolved | **resolved** |
| scikit-learn__scikit-learn-13135 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-13328 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-13496 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-13779 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-14141 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-14629 | unresolved | unresolved |
| scikit-learn__scikit-learn-14983 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-15100 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-25232 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-25747 | unresolved | unresolved |
| scikit-learn__scikit-learn-25931 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-25973 | **resolved** | **resolved** |
| scikit-learn__scikit-learn-26194 | unresolved | unresolved |
| sphinx-doc__sphinx-10323 | **resolved** | step limit |
| sphinx-doc__sphinx-10614 | unresolved (forced) | unresolved |
| sphinx-doc__sphinx-7590 | unresolved (forced) | unresolved |
| sphinx-doc__sphinx-7748 | unresolved (forced) | unresolved |
| sphinx-doc__sphinx-7889 | unresolved | **resolved** |
| sphinx-doc__sphinx-7985 | unresolved (forced) | unresolved (forced) |
| sphinx-doc__sphinx-8120 | **resolved** | **resolved** |
| sphinx-doc__sphinx-8265 | unresolved (forced) | **resolved** |
| sphinx-doc__sphinx-8548 | unresolved (forced) | unresolved (forced) |
| sphinx-doc__sphinx-8638 | unresolved (forced) | unresolved |
| sphinx-doc__sphinx-9229 | unresolved (forced) | step limit |
| sphinx-doc__sphinx-9258 | unresolved | **resolved** |
| sphinx-doc__sphinx-9281 | **resolved** | **resolved** |
| sphinx-doc__sphinx-9367 | **resolved** | **resolved** |
| sphinx-doc__sphinx-9658 | unresolved | **resolved** |
| sphinx-doc__sphinx-9673 | **resolved** | **resolved** |
| sphinx-doc__sphinx-9698 | **resolved** | **resolved** |
| sympy__sympy-11618 | **resolved** | **resolved** |
| sympy__sympy-12096 | **resolved** | **resolved** |
| sympy__sympy-12489 | unresolved (forced) | step limit (forced) |
| sympy__sympy-13031 | unresolved | **resolved** |
| sympy__sympy-13480 | **resolved** | **resolved** |
| sympy__sympy-15599 | unresolved (forced) | **resolved** |
| sympy__sympy-15875 | unresolved | unresolved |
| sympy__sympy-16450 | **resolved** | **resolved** |
| sympy__sympy-16597 | unresolved | step limit |
| sympy__sympy-17139 | **resolved** | **resolved** |
| sympy__sympy-17630 | unresolved | unresolved (forced) |
| sympy__sympy-18189 | **resolved** | **resolved** |
| sympy__sympy-18199 | unresolved | unresolved |
| sympy__sympy-19346 | **resolved** | **resolved** |
| sympy__sympy-19495 | unresolved (forced) | unresolved |
| sympy__sympy-19637 | **resolved** | **resolved** |
| sympy__sympy-20590 | **resolved** | **resolved** |
| sympy__sympy-23262 | **resolved** | **resolved** |
| sympy__sympy-24539 | **resolved** | **resolved** |
| sympy__sympy-24661 | **resolved** | **resolved** |

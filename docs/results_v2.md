# Results: version 2 of the tools on 50 new tasks

**This is a sample of 49 scored tasks with one run per task and configuration. It is not a SWE-bench
leaderboard result.** The first comparison is in [results.md](results.md). The two samples are
different tasks, so their numbers are not pooled or compared directly.

## In short

- **The tool changes helped B1:** 24 tasks resolved instead of 15.
- **For B2 it is undecided:** 20 instead of 15, which could be chance.
- **No RepoPilot configuration beat the plain shell baseline,** which resolved 28. It did better than
  B2 version 2. Against B1 version 2 the result is undecided.

## Setup

- Tasks: `instances/verified_sample50b_seed20261226.txt`, 50 tasks that no earlier list used. The
  version 2 changes were chosen after reading failures on the first 50, so they are measured here.
- The plan was written before any model ran on these tasks (decision 21 in [decisions.md](decisions.md)).
- Model: Nemotron 3.5 Super 120B on NVIDIA's free API, the same in all five configurations.
- Configurations: B0 is mini-swe-agent 3.1.0 with a shell. B1 is RepoPilot with its fixed tools. B2
  is B1 with a plan step and a deterministic review step. Version 1 is the code at commit `b0efa4a`,
  version 2 at `e26f011` (decision 20).
- 60 steps and 30 minutes a run. Only `submitted` runs have their patch scored (decision 17).
- Run from 2026-12-26 to 27 (UTC), one run at a time, the five configurations one after another for
  each task in rotating order, scored by the official harness.

**One task is excluded: django-13344.** Its official fix failed scoring twice, each time on a different
variant of one cache-expiry test (`test_set_many_expiration`), while the tests for the issue itself
passed. That looks like a timing-sensitive test. The exclusion follows the rule of decision 19. No
model ran on it, and it was not replaced. That leaves 49 of 50 tasks and 245 runs.

## Outcome

| | B0 baseline | B1 version 1 | B1 version 2 | B2 version 1 | B2 version 2 |
|---|---|---|---|---|---|
| Resolved | **28/49 (57%)** | **15/49 (31%)** | **24/49 (49%)** | **15/49 (31%)** | **20/49 (41%)** |
| 95% interval | 43% to 70% | 20% to 45% | 36% to 63% | 20% to 45% | 28% to 55% |
| Submitted | 44 | 25 | 37 | 21 | 38 |
| Resolved, of those submitted | 28/44 | 15/25 | 24/37 | 15/21 | 20/38 |
| Step limit | 5 | 12 | 12 | 12 | 11 |
| Gave up | 0 | 7 | 0 | 10 | 0 |
| Time limit (30 minutes) | 0 | 5 | 0 | 6 | 0 |
| Median steps | 35 | 29 | 31 | 24 | 35 |
| Mean input tokens per run | 552k | 296k | 363k | 287k | 362k |

### Did the changes help?

The main question, version 2 against version 1 on the same tasks (exact McNemar test, Holm correction
over the two):

| Pair | Only the first resolved | Only the second resolved | p | p, Holm |
|---|---|---|---|---|
| B1 version 2 and B1 version 1 | 10 | 1 | 0.012 | 0.023 |
| B2 version 2 and B2 version 1 | 8 | 3 | 0.227 | 0.227 |

- **B1: yes.** It gained 10 tasks and lost 1.
- **B2: undecided.** It gained 8 and lost 3. The direction is the same, but the test does not
  separate it from chance.
- **Gave up and time limit are gone.** They ended 28 of the 98 version 1 runs and none of the 98
  version 2 runs. The step limit still ended 23, about as many as before (24).

### Version 2 against the baseline, and B1 against B2

Secondary comparisons, Holm correction over the three:

| Pair | Only the first resolved | Only the second resolved | p | p, Holm |
|---|---|---|---|---|
| B0 baseline and B1 version 2 | 5 | 1 | 0.219 | 0.250 |
| B0 baseline and B2 version 2 | 8 | 0 | 0.008 | 0.023 |
| B1 version 2 and B2 version 2 | 4 | 0 | 0.125 | 0.250 |

- **B0 did better than B2.** B2 resolved no task that B0 did not.
- **B0 against B1 is undecided,** and so is B1 against B2. Undecided does not mean equal: with 49
  tasks only a large difference shows.
- **Nothing here shows that planning and review help.** B2 resolved no task that B1 did not. It does not
  show that they hurt either, because B2 hardly did them (see
  [History and B2](#history-and-b2-found-afterwards)).

## Changes left by unfinished runs

Unfinished runs score as empty patches. Every change that an unfinished run left behind was scored
afterwards with the official harness, 38 in all. This is a diagnostic and never counts in the scores.

| | B1 version 1 | B1 version 2 | B2 version 1 | B2 version 2 |
|---|---|---|---|---|
| Changes scored | 11 | 8 | 13 | 6 |
| Resolve the task | 5 | 1 | 5 | 2 |
| Official score | 15/49 | 24/49 | 15/49 | 20/49 |
| Score with these counted | 20/49 | 25/49 | 20/49 | 22/49 |

So part of the gain is that finished work is now submitted. With these counted, version 2 leads by 5
tasks instead of 9 for B1, and by 2 instead of 5 for B2. The baseline saves no change from an
unfinished run, so its five could not be checked.

What is left in version 2 is patches that were submitted but do not resolve the task (13 of 37 for B1,
18 of 38 for B2) and runs that reach the step limit (12 and 11). Each is labelled in
[failures_v2.md](failures_v2.md).

## History and B2, found afterwards

Found on 2026-12-28 by reading the code and the traces after the scores were known. The scores stand.

**B1 and B2 saw less of their own history than the baseline,** in both versions:

| | B0 baseline | B1 and B2 |
|---|---|---|
| The model's earlier reasoning | sent back at every step | dropped |
| Older tool results | all kept | all but the last 12 blanked |

- In version 2, 1,157 of 1,831 B1 turns and 1,132 of 1,820 B2 turns had no text besides the reasoning. Of
  those turns the model later saw only its tool calls.
- The blanking was not needed for space. The baseline's largest prompt was 42k tokens, and the model
  takes at least 262k.
- In B1 version 2, 142 of 589 file reads (24%) mostly repeated a read whose result had been blanked. The
  file had been edited in between in 24 of them. In the baseline 14 of 316 reads (4%) went back as far,
  counting only reads made with `sed -n`, so the two rates are not exactly comparable.
- Runs that reached the step limit repeated the most: a median of 8 calls for B1, counting these reads and
  identical searches and scripts, against 0 for resolved runs. Longer runs also have more chances to
  repeat, so this fits the explanation but does not prove it.

So the comparison with B0 is not only fixed tools against a shell. How much of the gap this explains has
not been measured. Version 3 of B1 changes only this (decision 22 in [decisions.md](decisions.md)). It
has only had a development trial on tasks used before (decision 23), which is not a result.

**B2 hardly tested planning and review.** In version 2 the plan request got no visible text in the first
turn in 47 of 49 runs, and the review raised no flag in any of the 38 runs that finished. B2 was close to
a second run of B1, so part of the difference between them may be chance.

## Interruptions and limits

- Docker stopped once, and the comparison was paused or stopped three more times (two laptop restarts
  and a closed session). Three runs were cut off and one could not start. All four were run again from
  scratch before they had a result. No run is missing.
- The model service was slower at times on the second day. The five runs of a task follow each other,
  so this should affect them about equally.
- These are single runs. In the [repeats](results.md#repeats) of the first comparison, outcomes were
  mostly stable, on ten tasks.
- The changes were tested together, so this does not show which of them helped.
- The baseline differs in more than the tools, see [above](#history-and-b2-found-afterwards) and
  [results.md](results.md#limits-of-the-comparison).

## By task

| Task | B0 baseline | B1 version 1 | B1 version 2 | B2 version 1 | B2 version 2 |
|---|---|---|---|---|---|
| astropy__astropy-13977 | unresolved | gave up | unresolved | gave up | unresolved |
| astropy__astropy-7166 | **resolved** | **resolved** | **resolved** | **resolved** | **resolved** |
| astropy__astropy-7336 | **resolved** | **resolved** | **resolved** | gave up | **resolved** |
| astropy__astropy-8707 | **resolved** | step limit | **resolved** | step limit | **resolved** |
| django__django-11276 | **resolved** | unresolved | **resolved** | **resolved** | unresolved |
| django__django-11728 | **resolved** | unresolved | unresolved | gave up | unresolved |
| django__django-11734 | step limit | step limit | step limit | step limit | step limit |
| django__django-11880 | **resolved** | **resolved** | **resolved** | **resolved** | **resolved** |
| django__django-12125 | step limit | step limit | **resolved** | step limit | unresolved |
| django__django-12708 | **resolved** | step limit | **resolved** | **resolved** | **resolved** |
| django__django-13109 | **resolved** | **resolved** | **resolved** | gave up | **resolved** |
| django__django-13343 | **resolved** | **resolved** | **resolved** | gave up | **resolved** |
| django__django-13410 | **resolved** | **resolved** | **resolved** | **resolved** | **resolved** |
| django__django-13807 | unresolved | unresolved | unresolved | unresolved | unresolved |
| django__django-14315 | unresolved | unresolved | unresolved | unresolved | unresolved |
| django__django-14493 | **resolved** | unresolved | **resolved** | unresolved | unresolved |
| django__django-14999 | **resolved** | unresolved | step limit | **resolved** | unresolved |
| django__django-15629 | unresolved | step limit | step limit | step limit | step limit |
| django__django-15731 | **resolved** | **resolved** | **resolved** | **resolved** | **resolved** |
| django__django-16139 | **resolved** | **resolved** | **resolved** | **resolved** | **resolved** |
| django__django-16256 | step limit | step limit | step limit | step limit | step limit |
| django__django-16454 | unresolved | step limit | unresolved | step limit | unresolved |
| django__django-16493 | **resolved** | gave up | **resolved** | **resolved** | **resolved** |
| django__django-16667 | unresolved | unresolved | unresolved | unresolved | unresolved |
| django__django-17084 | unresolved | step limit | step limit | step limit | step limit |
| matplotlib__matplotlib-25960 | unresolved | step limit | step limit | step limit | step limit |
| pydata__xarray-4695 | **resolved** | gave up | **resolved** | gave up | **resolved** |
| pydata__xarray-6992 | unresolved | gave up | unresolved | gave up | unresolved |
| pylint-dev__pylint-4604 | unresolved | step limit | step limit | step limit | unresolved |
| pylint-dev__pylint-4661 | unresolved | unresolved | unresolved | unresolved | unresolved |
| pytest-dev__pytest-5787 | **resolved** | **resolved** | **resolved** | step limit | **resolved** |
| pytest-dev__pytest-7571 | **resolved** | **resolved** | **resolved** | **resolved** | **resolved** |
| scikit-learn__scikit-learn-10297 | **resolved** | **resolved** | **resolved** | **resolved** | **resolved** |
| scikit-learn__scikit-learn-13439 | **resolved** | time limit | **resolved** | **resolved** | **resolved** |
| scikit-learn__scikit-learn-9288 | **resolved** | **resolved** | **resolved** | time limit | **resolved** |
| sphinx-doc__sphinx-10449 | unresolved | step limit | step limit | step limit | step limit |
| sphinx-doc__sphinx-7440 | **resolved** | **resolved** | step limit | **resolved** | step limit |
| sphinx-doc__sphinx-7454 | step limit | step limit | step limit | step limit | step limit |
| sphinx-doc__sphinx-8475 | **resolved** | **resolved** | **resolved** | **resolved** | **resolved** |
| sphinx-doc__sphinx-8721 | **resolved** | **resolved** | **resolved** | **resolved** | **resolved** |
| sympy__sympy-12481 | **resolved** | time limit | **resolved** | gave up | **resolved** |
| sympy__sympy-13091 | step limit | unresolved | step limit | unresolved | step limit |
| sympy__sympy-13615 | **resolved** | gave up | unresolved | time limit | unresolved |
| sympy__sympy-13798 | unresolved | unresolved | unresolved | gave up | unresolved |
| sympy__sympy-15976 | **resolved** | time limit | **resolved** | gave up | unresolved |
| sympy__sympy-18698 | unresolved | time limit | step limit | time limit | step limit |
| sympy__sympy-20438 | unresolved | gave up | unresolved | time limit | unresolved |
| sympy__sympy-21612 | unresolved | time limit | unresolved | time limit | step limit |
| sympy__sympy-24562 | **resolved** | gave up | unresolved | time limit | unresolved |

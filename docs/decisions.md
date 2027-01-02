# Decisions and deviations from BUILD_SPEC

Checked against langgraph 1.3.6, langgraph-checkpoint-sqlite 3.2.0, swebench 5.0.2,
litellm 1.115.0, Python 3.11 on WSL2 (2026-12-23).

The LangGraph contract tests all pass, so the plain-loop fallback is **not** used.

## Patch and workspace

1. **The diff base is a snapshot tree, not `base_commit`.** The SWE-bench image checked
   (marshmallow-1343) has an extra "SWE-bench" commit on top of `base_commit`; diffing against
   `base_commit` would put image setup into the patch, and resetting to it would undo the setup.
   `setup` records `git write-tree` of the workspace as found (`base_tree` in graph state).
2. **The patch covers only files changed by `apply_edit`,** not `git add -A`, so test by-products
   cannot enter it. Creating an ignored file is refused (`ignored_path`).
3. **Editing through a symlink is refused** (`symlink_path`): the change would land in a file the
   patch does not list.
4. A non-UTF-8 change is emitted as a binary patch so that it survives JSON.
5. `ExecResult.stdout` and `stderr` are bytes, to keep patches byte-exact.

## SWE-bench 5

6. There are no per-repository command tables any more. Rows carry `image` and `eval_script`.
7. **`eval_script` is a gold field.** It embeds the test patch and names the test files. Only the
   runner is taken from it, matched against a fixed list in `tasks/swebench.py`; anything else is
   refused.
8. The harness options are `--dataset_name` and `--split`, not `--dataset_id`. The harness takes
   no dataset revision, so it scores against the current one: compare it with the manifest.
9. `sanity` passes `--predictions_path gold`, so this package never reads a gold patch.

## Sandbox

10. The image's default user (root) is kept. All capabilities are dropped, there is no network and
    there are no mounts.
11. Commands run under `conda activate testbed` when the image has conda. The setup lines in
    `eval_script` (for example `pip install -e .`, and Django's locale generation) are **not**
    run. Whether that matters per repository is unverified; the pilot has to check it.

## Additions

12. `repopilot import-baseline` turns mini-swe-agent output into summaries, so that the spec's
    "scored with `repopilot score`" is possible.
13. `approve` and `--resume` restore the workspace before the graph continues, including in a new
    container.
14. A run without `--resume` over an unfinished instance is refused instead of overwriting it.

## Tool messages (after the first model trials)

15. `run_tests` accepts one string as a list of one selector. The schema shown to the model still
    says array; the selector is checked the same way. A string that starts with `[` is refused: it
    is a list written as text.
16. An `outside_workspace` refusal names the directory to use, and an empty literal search says that
    the pattern was matched as text. Both came from watching small models waste steps. Runs made
    before this change are not comparable with runs made after it.

## Scoring stopped runs (before the pilot)

17. Only `submitted` runs have their patch scored. Step, token, cost and time limits, `gave_up`
    and errors are scored as empty patches. A `model_error` or `sandbox_error` that comes from the
    service or the machine should be rerun, not counted.
18. The step limit is 60, not 40, in all three configurations, after the pilot. The 60 steps did
    not make either rerun task resolve, but two runs finished on their own after step 40. Results
    at 40 and at 60 are not mixed in one comparison. The token and wall-time limits are unchanged.

## The 50-task sample

19. `instances/verified_sample50_seed20261224.txt` is the sample. It is not redrawn. Before any
    model runs on it, the official fix and an empty patch are scored on each task. A task is
    excluded only if the official fix does not resolve it, or the empty patch does, after one
    retry and after the logs rule out an image pull or machine fault. An excluded task is excluded
    from all three configurations and is not replaced; results are reported as N of 50.

Checked on the sample (2026-12-24), before any model run: the official fix resolves all 50 tasks
and the empty patch resolves none, so nothing is excluded. The agent's test command was then run
on one existing test file in each of the 50 images, untouched and with no network. It ran tests in
all 50 and left no new files in the repository. In 46 the file passed. In psf__requests-2931,
pytest-dev__pytest-7236, scikit-learn__scikit-learn-10844 and scikit-learn__scikit-learn-25102
some tests failed or errored on untouched code. Those four files were run again under the B0
container settings (mini-swe-agent's `docker run` arguments, environment and shell, reproduced with
the docker command line) and the same tests failed by name, so the failures come from the image or
the missing network, not from the B1/B2 container. In requests the image's `httpbin` fixture is
broken and two tests need a connection; the other causes were not looked into.
This checks one file per task, so it narrows decision 11 but does not close it.

## Version 2 of the tools (after the 50-task comparison)

20. The tools, prompts and limits changed after the failures in [failures.md](failures.md) were
    read. Version 1 is the code at commit `b0efa4a`; results of the two versions are not mixed.
    The version 2 configs are `configs/nvidia_super_b1_v2.yaml` and `nvidia_super_b2_v2.yaml`.
    Every change is in the shared loop and tools, so B1 and B2 still differ only in the plan and
    the review. The changes were chosen after seeing the 50 tasks, so version 2 has to be measured
    on tasks that were not used here.

    - **`run_python` is new.** It runs a short script in the task's container, in the repository,
      with the tool timeout. A Python script can start processes, so this gives the model much of
      what a shell would, and BUILD_SPEC's "never a general shell" now holds only in the sense
      that no command string is built from model input. What contains the script is the container
      (no network, no mounts, no capabilities), as it already was for the tests that execute code
      the model edited. The workspace is recorded before each script and put back after it, so a
      script cannot change the patch or get round the edit rules. Files that git ignores are not
      put back.
    - **`run_tests` needs test names.** The whole suite is refused. Names are turned into the form
      the runner takes: labels for Django, files plus `-k` for sympy, paths for pytest. The first
      message and every refusal say what the form is. The test timeout is 300 seconds, not 600: the
      slowest named test run in the comparison took 73.
    - **A run of zero tests is reported as "NO TESTS RAN".** Sympy's runner exits with 0 when a name
      matches nothing. In version 1, 27 of 43 named sympy test runs ran no test and looked like
      passes to the model.
    - **The agent sees astropy tracebacks.** The harness command there has `--tb=no`; the agent's
      copy uses `--tb=short`.
    - **The model is told when little is left:** 10 steps, 5 minutes or a tenth of the input tokens,
      and more bluntly at 3 steps or 2 minutes. Each notice is in the trace.
      It is not submitted for: decision 17 stands, because B0 has no such rule either. A review
      with fewer than 3 steps or 1 minute left records its flags but does not reopen the run.
    - **The same call twice in a row is not run again.** The model gets a warning instead, and the
      fourth ends the run (it was the third).
    - **`search_text` tries the pattern as a regular expression** when the literal text is not found,
      and takes an `include` file-name pattern, an argument the model kept sending.

## The second 50 tasks (written before any model ran on them)

21. `instances/verified_sample50b_seed20261226.txt` is the second sample, drawn by
    `scripts/draw_second_sample.py` with the same stratified method from the 450 Verified tasks that
    no earlier list used. It is not redrawn, and the exclusion rule of decision 19 applies.
    Version 2 is frozen at commit `e26f011`; version 1 runs from a separate checkout of `b0efa4a`.

    - **Runs.** Each task is run once with B0 and with both versions of B1 and B2, 250 runs, with the
      model, step limit and wall-time limit of the first comparison. The five follow each other on a
      task and their order rotates from task to task. Tasks are taken in a shuffled order (seed
      20261226), so a comparison that stops early covers a random part of the sample.
    - **Main question: did the changes help?** Version 2 against version 1, for B1 and for B2: tasks
      resolved, exact McNemar test on the pairs, Holm correction over the two.
    - **Secondary:** B0 against B1 and B2 of version 2, and B1 against B2 of version 2, with a Holm
      correction over the three. Also the terminal states, and how many changes left by unfinished
      runs resolve the task; those never count in the scores.
    - **Stopping and missing runs.** It stops early only for time or machine reasons, never because of
      interim scores. A run lost to a machine or service fault is run again. If a configuration still
      cannot finish a task, that task leaves the pairs with that configuration, and this is reported.
    - **What it can show.** With 50 tasks only a large difference is detectable. A result that is not
      significant is reported as undecided, not as "no effect". All five configurations are reported
      whatever they show, and nothing is changed in version 2 while they run.

Done on 2026-12-27: 245 runs on 49 tasks. django-13344 is excluded, because its official fix failed
scoring twice. Results are in [results_v2.md](results_v2.md).

## Version 3 of B1: full history

22. B1 version 3 (`configs/nvidia_super_b1_v3.yaml`) differs from version 2 only in what the model sees of
    its own history. The reasons are in [results_v2.md](results_v2.md#history-and-b2-found-afterwards).

    - **`keep_reasoning: true`** sends the model's `reasoning_content` back with each earlier turn, as
      mini-swe-agent does. The default is false, which is the behaviour of versions 1 and 2.
    - **`keep_recent_results: null`** keeps every tool result. The default is still 12. BUILD_SPEC 5.7 says
      one compaction rule applies to every configuration, so a comparison of B1 with B2 must give both
      the same two settings.
    - The trace now records the reasoning in every configuration. This does not change what the model is
      sent.
    - Tools, prompts and limits are those of version 2. The input-token limit stays at 2 million; the
      baseline, with full history, used at most 1.2 million in a run of the second comparison.

    The change was chosen after reading both 50-task samples, so it has to be measured on tasks that
    neither used. It has only had the development trial described in decision 23.

## Version 4 of B1: a new prompt and a higher token limit

23. B1 version 4 (`configs/nvidia_super_b1_v4.yaml`) differs from version 3 in two things. They were chosen
    after a trial of version 3 on 20 tasks that had been used before. That trial is for development and
    is not a result.

    - **A new prompt** (`prompts/system_b1_v4.md`). It gives the number of steps, asks for a script that
      reproduces the issue, a first edit by about step 30, and a check of edge cases and parallel code
      before finishing. The baseline's prompt also asks for a reproduction and edge cases.
    - **The input-token limit is 4 million, not 2 million.** With the full history one trial run used 1.81
      million. The baseline has no such limit.

    The two are tried together on the same 20 tasks, so that trial cannot show which of them matters.
    Any claim needs tasks that were not used.

    **Outcome of the trial.** One run per task, on 20 used tasks picked to include ones version 2 missed:

    | | Baseline | B1 v2 | B1 v3 | B1 v4 |
    |---|---|---|---|---|
    | Resolved | 12 | 8 | 11 | 11 |
    | Stopped at 60 steps | 2 | 7 | 5 | 3 |
    | Total steps | 761 | 834 | 710 | 799 |
    | Input tokens (millions) | 11.1 | 8.4 | 15.2 | 19.8 |

    Version 4 gained two tasks over version 3 and lost two, so the trial shows no gain in resolved
    tasks. The first edit did not come earlier. In version 4 the median step was 17 and four runs made it
    after step 30. In version 3 the median was 16.5, with two runs after step 30 and one that never edited.
    The model did run more scripts: 176 calls to `run_python`, against 109. Two runs used more than 2
    million input tokens; neither was resolved.

    All three runs that stopped at 60 steps had changed the code and had been told in each of the last
    steps to call `finish`. They went on checking instead. In django-14999 the unsubmitted change is the
    same early return that version 3 submitted and that was resolved.

## Version 5 of B1: a forced finish on the last step

24. B1 version 5 (`configs/nvidia_super_b1_v5.yaml`) is version 3 with two changes. It keeps version 3's
    prompt, because version 4's resolved no more tasks and used more steps and tokens.

    - **`force_finish: true`.** If the run has changed the code, the model call on step 60 must be `finish`.
      The default is false. A run with no change is not forced, so an empty patch is never submitted this
      way. Runs that end on time, tokens or cost are not forced either.
    - **The input-token limit is 4 million**, as in version 4.

    How to force it was checked by sending the last request of the eight step-limited runs of versions 3
    and 4 again. With only `finish` in the tool list, the model still called other tools in seven of the
    eight. With `tool_choice` set to `finish` and the tool list unchanged, it called `finish` in all eight.

    Decision 17 does not change: only submitted runs are scored. But a forced finish submits what would
    have been an unfinished change, so it works much like scoring the leftover patch. mini-swe-agent has
    no such rule. Any comparison with it has to say so.

    The trial covers only the six used tasks on which version 3 or 4 ran out of steps. The unsubmitted
    changes of those runs are scored too, as a diagnostic, to show how much a forced finish could recover.
    Neither is a result.

    **Outcome of the trial.** All six runs called `finish` on their own, between steps 43 and 53, so none
    was forced. The rule has been exercised only in tests and in the repeated requests above. Three of the six
    were resolved (django-14999, django-12125, sphinx-10449). That says nothing about the rule: they were new
    attempts at tasks picked because an earlier run had failed.

    Of the seven unsubmitted changes, three were correct: one of four from version 3 (sphinx-10449) and
    two of three from version 4 (django-14999, django-12125). Had they been submitted, version 3 would
    have resolved 12 of the 20 tasks and version 4 would have resolved 13, instead of 11 each.

## A new B2 on version 5: a required plan and a fresh review

25. B2 version 5 (`configs/nvidia_super_b2_v5.yaml`) is B1 version 5 with a new plan step and a new review.
    There is no B2 version 3 or 4. Version 2 of B2 hardly planned or reviewed, so it did not test either.

    - **`require_plan: true`.** `apply_edit` is refused until the model has called `write_plan`, which asks for
      the cause, the change, other cases and the checks. The call stays in the history.
    - **`review_tests: true`.** After `finish`, the tests the model ran are run again, then on the original
      code. A test is reported only if it fails twice with the change and passes without it.
    - **`review_by_model: true`.** The same model gets a new conversation with only the issue and the diff,
      and answers ACCEPT or REVISE. This call counts as one of the 60 steps.
    - A change is sent back at most once. The test and model checks are skipped when fewer than 8 steps, 5
      minutes or 600,000 input tokens are left, and a review that fails does not stop the submission.

    The reviewer was tried first on 29 scored changes from used tasks outside the 20 trial tasks, one call
    each. It objected to 3 of 13 wrong changes and to 1 of 16 correct ones. With the verdict as a forced
    tool call it was 2 of 13 and 1 of 16. So it can be expected to catch few wrong changes. A review took
    91 seconds in the median and more than 10 minutes at worst, so it is limited to 7 minutes.

    The trial uses the same 20 used tasks as versions 3 and 4. It is to show whether the plan and the review
    now take place, and whether changes that are sent back get better or worse. For that, the change
    before the review is scored as well. It is not a result, and it does not compare B2 with the baseline.

    **Outcome of the trial.** Version 5 of B2 resolved 13 of the 20 tasks. Versions 3 and 4 of B1 resolved
    11 each and the baseline 12, in one run each. All 20 runs submitted a change, two of them through the
    forced finish on step 60: sphinx-7440, which was resolved, and django-15629, which was not. Without that
    rule the count is 12. With it, versions 3 and 4 would have had 12 and 13. So this trial shows no gain from
    the plan or the review. B1 version 5 has not been run on all 20 tasks.

    | Same 20 tasks, one run each | Resolved | Submitted | Steps | Input tokens |
    |---|---:|---:|---:|---:|
    | B0 (for context) | 12 | 18 | 761 | 11.1M |
    | B1 version 3 | 11 | 15 | 710 | 15.2M |
    | B1 version 4 | 11 | 17 | 799 | 19.8M |
    | B2 version 5 | 13 (12 without the forced finish) | 20 | 700 | 13.8M |

    The baseline has no forced finish, and these tasks have been used for development several times. The
    B0 row is there for context, not as a comparison.

    - **The plan now takes place.** All 20 runs wrote one before the first successful edit. One run had an
      edit refused first (sympy-18698).
    - **The reviewer found nothing.** It answered in 16 runs and accepted every change: 12 correct and 4
      wrong. In two runs it gave no answer within 7 minutes (xarray-6992, sympy-13615), and both
      changes were wrong. The two forced runs had no steps left for a review.
    - **The test rerun did not help either.** It ran on 18 changes. It flagged none of the 6 wrong ones and
      2 of the 12 correct ones (sympy-18698, sphinx-10449). In both, the flagged test asserted the old
      behaviour, and the official fix changes that same test. The check cannot tell such a test from
      a regression. The model kept both changes as they were, so no change got better or worse.
    - **The plan can miss the related case it asks for.** In django-11728, `replace_unnamed_groups` has the
      same fault as `replace_named_groups`. The plan did not name it, and the change fixed only one.

    The review therefore altered no submitted change in this trial. The effect of the plan alone has not
    been measured.

## The 100-task comparison (written before any model ran on these tasks)

26. `instances/verified_sample100_seed20261229.txt` is the third sample. `scripts/draw_third_sample.py`
    drew it once, with seed 20261229 and the same stratified method, from the 400 Verified tasks that are
    in no earlier list and have no earlier run. It is not redrawn.

    - **Question.** Has the tools-only agent caught up with the baseline? B0 (mini-swe-agent 3.1.0 with
      `configs/b0_overrides.yaml`) is compared with B1 version 5 (`configs/nvidia_super_b1_v5.yaml`), with
      the same model, 60 steps and 30 minutes. B2 is left out: its trial showed no gain (decision 25).
    - **Runs.** Each task is run once with each, 200 runs. The two follow each other on a task, and
      which goes first alternates. Tasks are taken in a shuffled order: the sorted ids, shuffled by Python's
      `random.Random(20261229)`. Counting from zero, B0 goes first on even positions.
    - **Frozen files.** `src`, `configs`, `prompts`, `pyproject.toml` and `uv.lock` stay as they are at commit
      `907e7f2` until the last run is scored.
    - **Exclusions.** Decision 19's rule applies: the official fix must resolve the task and an empty patch
      must not, with one retry. The check is made on each task just before its first model run. An excluded task
      is not replaced.
    - **Faults.** A run lost to a machine or service fault is run again, and only for that reason. A task
      that one side still cannot finish leaves the comparison, and is named.

    **Main score.** Tasks resolved, paired by task, with B1 as configured. Two readings are fixed now. Both can
    hold; if neither does, the result is "undecided".

    - *One is better*: the exact two-sided McNemar test gives p below 0.05.
    - *B1 is less than 10 points behind*: the 95% interval of B1's rate minus B0's lies above -10 points.
      The interval is the paired Wald interval after adding 0.5 to each of the four cells. "Caught up" is only
      used in this sense. A test that is not significant does not show it.

    **Second score.** It must be reported beside the main one. B1 has to call `finish` on step 60 if it changed
    the code, and the baseline has no such rule. So every B1 run finished that way is counted as
    unresolved, and the same test and interval are repeated. This is a cautious figure, because the model
    might have finished on step 60 by itself. If a reading holds only for the main score, the headline
    says that it depends on the forced finish. The baseline's step-limited runs leave no patch, so there is no
    matching figure for it.

    **Also reported, without tests:** terminal states, steps, input tokens and time.

    **What it can show.** Simulated with 100 tasks and 40,000 repetitions:

    | True share solved by only B1 / only B0 | B0 found better | B1 found less than 10 points behind |
    |---|---:|---:|
    | 5% / 5% (equal) | 1% | 87% |
    | 8% / 8% (equal) | 1% | 71% |
    | 4% / 12% (8 points behind) | 44% | 9% |
    | 2% / 12% (10 points behind) | 74% | 4% |
    | 10% / 2% (8 points ahead) | 0% | 100% |

    In the last row B1 is found better in 56% of the repetitions. Exclusions lower these figures slightly.

    **Conduct.** No scores are looked at before the end. `scripts/analyze_b0_b1.py` does the analysis and shows
    none until every task is accounted for. It was tested on the second sample, where it gives the published
    counts. The comparison stops early only for time or machine reasons. The result is reported whatever it is,
    and is not pooled with the earlier samples.

    **Outcome.** The runs ended on 2026-12-31 and are reported in [results_v3.md](results_v3.md).

## A baseline with the same ending (written before it was built)

27. **Question.** In the 100-task comparison most of B1's lead came from tasks on which the baseline ran out of
    steps. B1 has two things there that the baseline lacks: warnings from 10 steps before the limit, and a forced
    finish on the last step. Does B1 version 5 still resolve more tasks when the baseline has both?

    **The new baseline, B0-E ("same ending").** It is mini-swe-agent 3.1.0 with `configs/b0_overrides.yaml`,
    the same prompt and two additions. Until step 50, or 25 minutes, nothing differs from B0.

    - **Warnings.** They come at the same points as B1's: from 10 steps or 5 minutes before the limit, and in the
      stricter wording from 3 steps or 2 minutes. They are added to the last command's output, as in B1. The
      wording is B1's, with "submit your patch" for "call finish" and a reminder that this takes separate
      commands. B1's warning about input tokens has no counterpart, because the baseline has no such limit.
    - **Forced finish.** If step 60 ends without a submission and the code has changed, the harness submits the
      change. A run without a change, or one that ends on time, cost or an error, is not forced. B1 is not
      forced then either.
    - **What is submitted.** The difference between the working tree and a snapshot taken before the first step:
      changes to files git already tracks, and new `.py` files. Left out are test files (`is_test_path`),
      untracked files at the repository root, and `patch.txt`. The snapshot uses its own index file, so the model's
      `git diff` is not affected, and commits by the model do not hide changes.

    **Differences that stay, to be reported with the result.**

    - B0-E can work on step 60. B1 has to spend it on `finish`. This favours the baseline.
    - B1's forced call can be refused, as in django-16263. B0-E's cannot fail that way. B1 is not
      repaired for this comparison.
    - B1 only submits files changed with its edit tool. B0-E has a shell, so a stray new file can get in.
    - One command may take 10 minutes in B0-E. In B1 the limit is 2 minutes, or 5 for tests.

    **Part 1: build and check, on used tasks only.** Nothing here is a result.

    - B0-E is a subclass in `scripts/`, started by a small wrapper. The installed package is not edited. A forced
      run keeps the exit status `Submitted` and gets its own `forced` mark in the trajectory. An unknown status
      would be read as a model error, and the run would be repeated.
    - Tests cover each warning point, a forced run, a run with no change, a stop on time, a commit by
      the model, a new source file, and the exact bytes of the patch.
    - **Replay.** The commands of the 23 step-limited baseline runs of the third sample are run again in fresh
      containers, without a model. The collected changes are scored. This shows how many of those runs held
      a correct fix. It cannot show what the warnings would have done. As a check of the method, ten submitted
      runs, drawn with seed 20261231, are replayed as well, and their patches are compared with the originals.
      Runs whose exit codes differ on replay are named.
    - Two to four live runs on used tasks, at least one with a low step limit so that it is forced.
    - The replay and these runs may only lead to repairs of faults. They change neither the design nor the size of
      part 2.

    **Part 2: the comparison, on new tasks.**

    - **Tasks.** 200, drawn once with seed 20261231 and the same stratified method from the 300 Verified tasks
      that are in no list and have no run. They are drawn after part 1 is committed.
    - **Runs.** B0-E and B1 version 5, each once per task, 400 runs, with the same model, 60 steps and 30 minutes.
      Tasks are taken in the order of the sorted ids shuffled by `random.Random(20261231)`. Counting from zero,
      B0-E goes first on even positions.
    - **Frozen files.** B1 is that of commit `907e7f2`. `src`, `configs`, `prompts`, `pyproject.toml`, `uv.lock`,
      the B0-E files, the sample and the analysis script stay as they are at a commit made before the first run.
    - **Exclusions.** As in decision 26: the official fix must resolve the task and an empty patch must not, with
      one retry. An excluded task is not replaced.
    - **Reruns.** A run lost to a machine or service fault, a pause or the end of a session is run again, and
      is not scored first. A run that merely reached a limit is never run again.
    - **If the model is withdrawn.** The tasks finished by both are analysed, and the others are named.
      The model is not changed.

    **Main score.** Tasks resolved, paired by task, both as configured. Two readings:

    - *One is better*: the exact two-sided McNemar test gives p below 0.05.
    - *About equal*: the whole 95% interval of B1's rate minus B0-E's lies between -10 and +10 points. The
      interval is that of decision 26.

    If both hold, the headline says that one is better by less than 10 points. If neither does, the result is
    "undecided". A test that is not significant does not show that they are equal.

    **Also reported, without tests:** the score with forced runs of both counted as unresolved, the number of
    warned and forced runs and how many resolved, end states, steps, input tokens and time.

    **What it can show.** Simulated with 20,000 repetitions, in percent of them. A repetition can count for
    both readings:

    | True share solved by only B1 / only B0-E | Tasks | One found better | About equal | Undecided |
    |---|---:|---:|---:|---:|
    | 5% / 5% (equal) | 100 | 2 | 73 | 24 |
    | | 200 | 3 | 98 | 0 |
    | 8% / 8% (equal) | 100 | 2 | 42 | 55 |
    | | 200 | 3 | 88 | 9 |
    | 10% / 5% (5 points apart) | 100 | 18 | 25 | 57 |
    | | 200 | 38 | 47 | 16 |
    | 12% / 4% (8 points apart) | 100 | 43 | 8 | 48 |
    | | 200 | 78 | 12 | 10 |

    With 100 tasks an undecided result would be likely, so 200 are used. That leaves about 100 unused tasks.

    **What it cannot show.** The plain baseline is not run again. So this does not measure how much
    the new ending helps the baseline, or which of its two parts matters. It says nothing about other models or
    step limits.

    **Conduct.** No scores and no end states are shown before the last run is scored. While it runs, only the number
    of finished runs and faults are looked at. The result is reported whatever it is, and is not pooled with
    earlier samples.

    **Outcome of part 1 (2026-12-31).** B0-E is `scripts/b0_same_ending.py` and the replay is
    `scripts/replay_b0.py`. The design is unchanged.

    - **Replay.** All 33 runs gave the same exit code for every command. The ten submitted runs gave back
      their patch byte for byte, the collection rule gave the same patch, and the scores were the same.
    - **7 of the 23 step-limited runs held a correct fix.** Two had no change left. With those 7 counted, the
      baseline has 69 of 99 and B1 74, with 9 tasks only B1 resolved and 4 only the baseline did (p = 0.27). This
      was worked out after the scores were known and leaves out the warnings, so it is not a result.
    - **Four live runs on used tasks.** django-11066 submitted by itself after 17 steps, without a warning.
      With a limit of 8 steps, django-14089 was forced and resolved. sympy-22456 and django-11490 had 60
      steps, were warned from step 50 and were not forced. In both the model had undone its own change in
      the last two steps, and a replay found no source change left.
    - **One repair.** If reading the change fails, it is tried once more, so that a slow machine does not cost a
      finished change. Runs in which it still fails are named with the result of part 2. None has so far.

    **Preparation of part 2 (2026-12-31, before any run on these tasks).**

    - The sample is `instances/verified_sample200_seed20261231.txt`, drawn once by
      `scripts/draw_fourth_sample.py`: 100 Django tasks, 20 SymPy and 80 from eight other projects.
      It shares no task with an earlier list.
    - The analysis is `scripts/analyze_same_ending.py`. It shows nothing until every task is accounted for, and
      refuses baseline runs that are not B0-E. With that refusal bypassed for the check, it gives the published
      counts on the 100-task comparison. A run counts as warned if it got a warning about steps or about time.
    - **A rule the plan lacked.** After three faults in a row the runner stops and tests the model. If the model
      answers and this happens twice on the same task, the task is skipped. Its logs are read. If they show no
      passing service fault, it leaves the comparison and is named, as in decision 26.
    - The runner prints no scores and no end states. It was tested with a stand-in for the model, and with one
      full run of both agents on django-11066, a used task.

    **Outcome of part 2.** The runs ended on 2027-01-02 and are reported in [results_v4.md](results_v4.md). B1
    resolved 139 of 198 tasks and B0-E 122, with 22 tasks only B1 resolved and 5 only B0-E did (p = 0.0015). The
    interval is +3.5 to +13.5 points. By the readings above, B1 is better. The "about equal" reading is not met,
    because the interval reaches past 10 points.

    - **A rule the plan lacked.** It did not say what happens when scoring itself never ends. B0-E's patch for
      sphinx-7985 hung the tests to the 30-minute limit. On 2027-01-02, before any scores were opened, this was
      set: score the same patch again, and the official fix too. If only the patch hangs, it counts as unresolved.
      That is what happened.

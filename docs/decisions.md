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

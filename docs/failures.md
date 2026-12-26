# Why the unresolved runs failed

Labels for the 82 unresolved runs of the [50-task comparison](results.md): 19 for the baseline (B0),
28 for tools only (B1) and 35 for plan and review (B2).

**How they were made.** Claude, the AI assistant used to build this project, assigned them.
The 21 submitted patches were each read against the official fix and the failing tests. The 61
unfinished runs were labelled by script from their traces. No person has checked them yet.

## Labels

| Label | B0 | B1 | B2 |
|---|---|---|---|
| Budget or loop: stopped before submitting | 7 | 22 | 32 |
| Incomplete fix | 5 | 3 | 2 |
| Wrong fix | 4 | 3 | 0 |
| Regression: fixed the issue, broke another test | 2 | 0 | 0 |
| Localisation miss: changed the wrong place | 0 | 0 | 1 |
| Environment | 1 | 0 | 0 |
| **Total** | **19** | **28** | **35** |

## How the unfinished runs ended

| | B0 | B1 | B2 |
|---|---|---|---|
| Whole-suite test runs used up the time | 0 | 4 | 8 |
| Repeated the whole test suite (three identical calls) | 0 | 4 | 7 |
| Repeated one selected test command (three identical calls) | 0 | 1 | 5 |
| Searched and read for 60 steps, never edited | 0 | 4 | 7 |
| Still editing or testing at the step limit | 6 | 9 | 5 |
| Wrote test scripts, no fix attempted | 1 | 0 | 0 |

## What stands out

- **B1 and B2 cannot run a script.** In 36 of their 100 runs the model tried to create a file with a
  test-like name, usually a small reproduction script, and was refused by the rule that protects
  test files. Even an allowed script could not have been run.
- **Whole-suite runs are the costliest habit.** They ended 23 of the 54 unfinished B1 and B2 runs,
  and took about 3 hours in B1 and 6 in B2. Several followed a refused script.
- **Searches missed.** `search_text` treats the pattern as plain text unless told otherwise. The
  model sent regular expressions anyway, and got the "matched as literal text" hint 395 times.
- **Some work was thrown away.** 21 unfinished B1 and B2 runs had already changed a file that the
  official fix changes. They score as empty patches (decision 17). Scored afterwards, 10 of the 21
  resolve the task: 3 of 8 in B1 and 7 of 13 in B2 (see [results.md](results.md)).
- **One failure may be a flaky test.** The B0 patch for matplotlib-20859 has the same logic as the
  official fix, but an unrelated test failed. Scored three more times, the same patch passed each
  time. The official score stands.

These are patterns in the traces. Harder tasks may cause both the habit and the failure, so none of
this shows that a fix would raise the score.

## By run

| Task | Configuration | Label | Detail |
|---|---|---|---|
| astropy__astropy-12907 | B1 | budget or loop | repeated the whole test suite |
| astropy__astropy-13033 | B0 | wrong fix | new error message lists missing columns; the tests want another wording |
| astropy__astropy-13033 | B1 | wrong fix | new error message lists missing columns; the tests want another wording |
| astropy__astropy-13033 | B2 | budget or loop | repeated the whole test suite |
| django__django-11133 | B1 | budget or loop | repeated the whole test suite |
| django__django-11211 | B1 | budget or loop | searched and read, never edited |
| django__django-11211 | B2 | localisation miss | patched the generic foreign key lookup; the fix belongs in `UUIDField` |
| django__django-11555 | B2 | budget or loop | searched and read, never edited |
| django__django-11815 | B1 | budget or loop | repeated one selected test command; left a change in the right file; script refused |
| django__django-12325 | B0 | incomplete fix | prefers the parent link but still treats other one-to-one fields as candidates |
| django__django-12325 | B1 | budget or loop | still editing or testing at the step limit; left a change in the right file that resolves the task; script refused |
| django__django-12325 | B2 | budget or loop | repeated one selected test command; left a change in the right file that resolves the task; script refused |
| django__django-13023 | B1 | incomplete fix | catches `TypeError` but not `ValueError` |
| django__django-13023 | B2 | incomplete fix | catches `TypeError` but not `ValueError` |
| django__django-13033 | B0 | budget or loop | still editing or testing at the step limit |
| django__django-13033 | B1 | budget or loop | still editing or testing at the step limit; left a change in the right file that resolves the task; script refused |
| django__django-13033 | B2 | budget or loop | still editing or testing at the step limit; left a change in the right file that resolves the task; script refused |
| django__django-13346 | B0 | wrong fix | `KeyTransformIn` reuses the numeric mixin, which does not convert the values |
| django__django-13346 | B1 | budget or loop | still editing or testing at the step limit; left a change in the right file; script refused |
| django__django-13346 | B2 | budget or loop | searched and read, never edited |
| django__django-13417 | B1 | budget or loop | searched and read, never edited |
| django__django-13417 | B2 | budget or loop | searched and read, never edited |
| django__django-14122 | B2 | budget or loop | still editing or testing at the step limit; left a change in the right file that resolves the task |
| django__django-14140 | B0 | wrong fix | guards the crash; the tests want a changed `deconstruct()` format |
| django__django-14140 | B1 | wrong fix | guards the crash; the tests want a changed `deconstruct()` format |
| django__django-14140 | B2 | budget or loop | repeated one selected test command; left a change in the right file; script refused |
| django__django-14376 | B0 | incomplete fix | changed `base.py`, missed `client.py` |
| django__django-14376 | B1 | incomplete fix | changed `base.py`, missed `client.py` |
| django__django-14376 | B2 | incomplete fix | changed `base.py`, missed `client.py` |
| django__django-14500 | B0 | wrong fix | changed which replaced migrations are unapplied; the squashed one still is not |
| django__django-14500 | B2 | budget or loop | still editing or testing at the step limit; left a change in the right file that resolves the task |
| django__django-16032 | B0 | budget or loop | wrote test scripts, no fix attempted |
| django__django-16032 | B1 | budget or loop | searched and read, never edited |
| django__django-16032 | B2 | budget or loop | searched and read, never edited |
| django__django-16100 | B0 | regression | wrapped the whole view in a transaction, which broke a query-order test |
| django__django-16100 | B2 | budget or loop | repeated one selected test command; left a change in the right file |
| django__django-16938 | B0 | incomplete fix | fixed the Python serializer, missed the XML one |
| django__django-16938 | B1 | budget or loop | searched and read, never edited |
| django__django-16938 | B2 | budget or loop | searched and read, never edited |
| matplotlib__matplotlib-20859 | B0 | environment | same logic as the official fix; an unrelated, probably timing-based test failed |
| matplotlib__matplotlib-20859 | B2 | budget or loop | repeated the whole test suite; script refused |
| matplotlib__matplotlib-24026 | B2 | budget or loop | repeated the whole test suite; left a change in the right file that resolves the task; script refused |
| psf__requests-5414 | B1 | budget or loop | still editing or testing at the step limit; script refused |
| psf__requests-5414 | B2 | budget or loop | repeated one selected test command |
| pydata__xarray-3993 | B2 | budget or loop | still editing or testing at the step limit; left a change in the right file that resolves the task |
| pydata__xarray-4687 | B0 | budget or loop | still editing or testing at the step limit |
| pydata__xarray-4687 | B1 | budget or loop | still editing or testing at the step limit; left a change in the right file; script refused |
| pydata__xarray-4687 | B2 | budget or loop | repeated the whole test suite; left a change in the right file; script refused |
| pydata__xarray-6599 | B0 | budget or loop | still editing or testing at the step limit |
| pydata__xarray-6599 | B1 | budget or loop | repeated the whole test suite; script refused |
| pydata__xarray-6599 | B2 | budget or loop | repeated the whole test suite; script refused |
| pytest-dev__pytest-7236 | B1 | budget or loop | still editing or testing at the step limit; left a change in the right file that resolves the task; script refused |
| pytest-dev__pytest-7236 | B2 | budget or loop | searched and read, never edited |
| scikit-learn__scikit-learn-13124 | B0 | regression | passes the new test, breaks a test of repeatable splits |
| scikit-learn__scikit-learn-13124 | B2 | budget or loop | whole-suite test runs used up the time; left a change in the right file; script refused |
| scikit-learn__scikit-learn-13142 | B2 | budget or loop | whole-suite test runs used up the time; left a change in the right file that resolves the task |
| scikit-learn__scikit-learn-25102 | B1 | budget or loop | whole-suite test runs used up the time; script refused |
| scikit-learn__scikit-learn-25102 | B2 | budget or loop | whole-suite test runs used up the time; script refused |
| sphinx-doc__sphinx-11445 | B0 | budget or loop | still editing or testing at the step limit |
| sphinx-doc__sphinx-11445 | B1 | budget or loop | still editing or testing at the step limit; left a change in the right file; script refused |
| sphinx-doc__sphinx-11445 | B2 | budget or loop | searched and read, never edited |
| sphinx-doc__sphinx-7462 | B0 | incomplete fix | stops the crash but does not output `()`; missed `pycode/ast.py` |
| sphinx-doc__sphinx-7462 | B1 | incomplete fix | stops the crash but does not output `()`; missed `pycode/ast.py` |
| sphinx-doc__sphinx-7462 | B2 | budget or loop | repeated one selected test command; left a change in the right file |
| sphinx-doc__sphinx-8621 | B1 | wrong fix | drops empty parts, so a lone `-` is not marked as a key |
| sphinx-doc__sphinx-8621 | B2 | budget or loop | still editing or testing at the step limit; left a change in the right file; script refused |
| sympy__sympy-13551 | B1 | budget or loop | whole-suite test runs used up the time |
| sympy__sympy-13551 | B2 | budget or loop | repeated the whole test suite |
| sympy__sympy-14248 | B0 | budget or loop | still editing or testing at the step limit |
| sympy__sympy-14248 | B1 | budget or loop | whole-suite test runs used up the time |
| sympy__sympy-14248 | B2 | budget or loop | repeated the whole test suite |
| sympy__sympy-14711 | B2 | budget or loop | whole-suite test runs used up the time; script refused |
| sympy__sympy-15349 | B1 | budget or loop | whole-suite test runs used up the time; script refused |
| sympy__sympy-15349 | B2 | budget or loop | whole-suite test runs used up the time; script refused |
| sympy__sympy-21930 | B0 | incomplete fix | braces added in two printers, missed the tensor one |
| sympy__sympy-21930 | B1 | budget or loop | still editing or testing at the step limit |
| sympy__sympy-21930 | B2 | budget or loop | whole-suite test runs used up the time; script refused |
| sympy__sympy-22080 | B0 | budget or loop | still editing or testing at the step limit |
| sympy__sympy-22080 | B1 | budget or loop | repeated the whole test suite |
| sympy__sympy-22080 | B2 | budget or loop | whole-suite test runs used up the time |
| sympy__sympy-23413 | B1 | budget or loop | still editing or testing at the step limit; left a change in the right file; script refused |
| sympy__sympy-23413 | B2 | budget or loop | whole-suite test runs used up the time; script refused |

"Script refused" means that the run tried to create or edit a file protected as a test file.

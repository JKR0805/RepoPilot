# Why the unresolved version 2 runs failed

Labels for the 75 unresolved runs of the baseline (B0, 21), tools only (B1 version 2, 25) and plan and
review (B2 version 2, 29) in the [second comparison](results_v2.md). The version 1 runs on these tasks
are not labelled. The first round is in [failures.md](failures.md).

**How they were made.** Claude, the AI assistant used to build this project, assigned them after the
scores were known. The 47 submitted patches were each read against the official fix and the failing
tests. The 28 unfinished runs were labelled from their traces. No person has checked them yet.

## Labels

| Label | B0 | B1 | B2 |
|---|---|---|---|
| Budget or loop: stopped before submitting | 5 | 12 | 11 |
| Incomplete fix | 5 | 6 | 6 |
| Wrong fix | 4 | 2 | 4 |
| Regression: fixed the issue, broke another test | 1 | 1 | 3 |
| Localisation miss: changed the wrong place | 1 | 1 | 1 |
| Test asks for more than the issue says | 5 | 3 | 4 |
| **Total** | **21** | **25** | **29** |

The last label is new. In those runs the patch does what the issue asks, but the official test needs
something the issue does not mention, such as an exact value or a new constant. This is a judgement,
and the official scores stand.

## How the unfinished runs ended

All 28 reached the 60-step limit.

| | B0 | B1 | B2 |
|---|---|---|---|
| Still editing or testing | 3 | 7 | 5 |
| First edit in the last five steps | 0 | 1 | 2 |
| Searched, read or ran scripts, no fix attempted | 2 | 4 | 4 |

## What stands out

- **Most failures are shared with the baseline.** B0 also failed 20 of the 25 tasks that B1 failed, and
  21 of the 29 that B2 failed. In 8 of B1's 13 submitted failures and 9 of B2's 18, the baseline made
  the same mistake with a full shell. That points to the model or the task more than to the tools.
- **The existing tests did not catch most wrong patches.** In 23 of the 31 submitted failures of B1 and
  B2, every test run after the last edit passed. The missing part was a case that no existing test
  covers.
- **Failing tests did not stop a submission.** B2 submitted django-14493 after a run with 30 errors
  that its own change had caused. It also submitted sympy-15976 with two failing tests, one of them a
  real break. Its review step does not look at test results.
- **The step notices helped little.** The model is told at every step from 10 steps left. Of the 36 B1
  and B2 runs that got that far, 13 submitted and 6 of those resolved the task. Three of the 23 that did
  not submit had a correct change in place.
- **The version 1 habits are gone.** No run was ended by whole-suite tests or repeated calls.

These are patterns in the traces, on tasks where the runs failed. None of this shows that a change
would raise the score.

## By run

B1 and B2 are version 2.

| Task | Configuration | Label | Detail |
|---|---|---|---|
| astropy__astropy-13977 | B0 | incomplete fix | returns `NotImplemented` when converting a value fails, but not when finding the converters or checking `out` fails |
| astropy__astropy-13977 | B1 | incomplete fix | returns `NotImplemented` when converting a value fails, but not when finding the converters or checking `out` fails |
| astropy__astropy-13977 | B2 | incomplete fix | returns `NotImplemented` when converting a value fails, but not when finding the converters or checking `out` fails |
| django__django-11276 | B2 | wrong fix | calls `html.escape()` but turns `&#x27;` back into `&#39;`; the issue accepts the new form and the tests want it |
| django__django-11728 | B1 | incomplete fix | handles a trailing named group, missed the unnamed one |
| django__django-11728 | B2 | incomplete fix | handles a trailing named group, missed the unnamed one |
| django__django-11734 | B0 | budget or loop | searched, read or ran scripts, no fix attempted |
| django__django-11734 | B1 | budget or loop | searched, read or ran scripts, no fix attempted |
| django__django-11734 | B2 | budget or loop | searched, read or ran scripts, no fix attempted |
| django__django-12125 | B0 | budget or loop | still editing or testing at the step limit |
| django__django-12125 | B2 | localisation miss | changed the serializer for deconstructible objects; the fix belongs in `TypeSerializer` |
| django__django-13807 | B0 | incomplete fix | quotes the table name, not the column names |
| django__django-13807 | B1 | incomplete fix | quotes the table name, not the column names |
| django__django-13807 | B2 | incomplete fix | quotes the table name, not the column names |
| django__django-14315 | B0 | incomplete fix | fixed the PostgreSQL client, missed the empty case in the base client |
| django__django-14315 | B1 | wrong fix | the base client now crashes when the environment is `None`; missed the PostgreSQL client |
| django__django-14315 | B2 | wrong fix | the base client now crashes when the environment is `None`; missed the PostgreSQL client |
| django__django-14493 | B2 | regression | moved the line that resets a flag out of the loop instead of adding one; broke 30 tests |
| django__django-14999 | B1 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task |
| django__django-14999 | B2 | incomplete fix | skips the table rename but still alters the related fields |
| django__django-15629 | B0 | incomplete fix | handles a changed collation on the key, but foreign keys still do not take it over |
| django__django-15629 | B1 | budget or loop | first edit in the last five steps; its unsubmitted change does not resolve the task |
| django__django-15629 | B2 | budget or loop | searched, read or ran scripts, no fix attempted |
| django__django-16256 | B0 | budget or loop | still editing or testing at the step limit |
| django__django-16256 | B1 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task |
| django__django-16256 | B2 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task |
| django__django-16454 | B0 | regression | passes the new arguments to every subparser, which breaks a plain `ArgumentParser` |
| django__django-16454 | B1 | regression | passes the new arguments to every subparser, which breaks a plain `ArgumentParser` |
| django__django-16454 | B2 | regression | passes the new arguments to every subparser, which breaks a plain `ArgumentParser` |
| django__django-16667 | B0 | test asks for more | no longer crashes and the form is invalid; the test wants the exact value `0-0-0` |
| django__django-16667 | B1 | test asks for more | no longer crashes and the form is invalid; the test wants the exact value `0-0-0` |
| django__django-16667 | B2 | test asks for more | no longer crashes and the form is invalid; the test wants the exact value `0-0-0` |
| django__django-17084 | B0 | wrong fix | raises a clearer error instead of making the query work |
| django__django-17084 | B1 | budget or loop | searched, read or ran scripts, no fix attempted |
| django__django-17084 | B2 | budget or loop | searched, read or ran scripts, no fix attempted |
| matplotlib__matplotlib-25960 | B0 | test asks for more | the first failing check is off by 3e-14 of a pixel, where the test wants exactly 0 |
| matplotlib__matplotlib-25960 | B1 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task |
| matplotlib__matplotlib-25960 | B2 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task |
| pydata__xarray-6992 | B0 | wrong fix | stops the length from going negative; the stale coordinate names stay |
| pydata__xarray-6992 | B1 | incomplete fix | drops the stale names in `reset_index`, missed the other index changes the tests check |
| pydata__xarray-6992 | B2 | wrong fix | stops the length from going negative; the stale coordinate names stay |
| pylint-dev__pylint-4604 | B0 | test asks for more | same logic as the official fix; the test file imports a constant that only the official fix adds |
| pylint-dev__pylint-4604 | B1 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task (same missing constant as above) |
| pylint-dev__pylint-4604 | B2 | test asks for more | same logic as the official fix; the test file imports a constant that only the official fix adds |
| pylint-dev__pylint-4661 | B0 | test asks for more | uses the data folder the issue names; the test wants the cache folder from a new dependency |
| pylint-dev__pylint-4661 | B1 | test asks for more | uses the data folder the issue names; the test wants the cache folder from a new dependency |
| pylint-dev__pylint-4661 | B2 | test asks for more | uses the data folder the issue names; the test wants the cache folder from a new dependency |
| sphinx-doc__sphinx-10449 | B0 | wrong fix | skips classes altogether, so their parameter types disappear too |
| sphinx-doc__sphinx-10449 | B1 | budget or loop | searched, read or ran scripts, no fix attempted |
| sphinx-doc__sphinx-10449 | B2 | budget or loop | first edit in the last five steps |
| sphinx-doc__sphinx-7440 | B1 | budget or loop | still editing or testing at the step limit; its unsubmitted change resolves the task |
| sphinx-doc__sphinx-7440 | B2 | budget or loop | still editing or testing at the step limit; its unsubmitted change resolves the task |
| sphinx-doc__sphinx-7454 | B0 | budget or loop | searched, read or ran scripts, no fix attempted |
| sphinx-doc__sphinx-7454 | B1 | budget or loop | searched, read or ran scripts, no fix attempted |
| sphinx-doc__sphinx-7454 | B2 | budget or loop | searched, read or ran scripts, no fix attempted |
| sympy__sympy-13091 | B0 | budget or loop | still editing or testing at the step limit |
| sympy__sympy-13091 | B1 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task |
| sympy__sympy-13091 | B2 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task |
| sympy__sympy-13615 | B1 | wrong fix | leaves the whole expression unevaluated, so the number is not removed |
| sympy__sympy-13615 | B2 | wrong fix | leaves the whole expression unevaluated, so the number is not removed |
| sympy__sympy-13798 | B0 | test asks for more | accepts any symbol; the test wants a dot between numbers when the symbol is a space |
| sympy__sympy-13798 | B1 | test asks for more | accepts any symbol; the test wants a dot between numbers when the symbol is a space |
| sympy__sympy-13798 | B2 | test asks for more | accepts any symbol; the test wants a dot between numbers when the symbol is a space |
| sympy__sympy-15976 | B2 | regression | fixed the presentation printer, but changed the content printer too and broke its test |
| sympy__sympy-18698 | B0 | wrong fix | also changes `factor_list`, and does not combine factors of multiplicity 1 |
| sympy__sympy-18698 | B1 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task |
| sympy__sympy-18698 | B2 | budget or loop | still editing or testing at the step limit; its unsubmitted change does not resolve the task |
| sympy__sympy-20438 | B0 | incomplete fix | fixed `is_subset`, missed the comparison and the crash in `simplify` |
| sympy__sympy-20438 | B1 | incomplete fix | fixed `is_subset`, missed the comparison and the crash in `simplify` |
| sympy__sympy-20438 | B2 | incomplete fix | fixed `is_subset`, missed the comparison and the crash in `simplify` |
| sympy__sympy-21612 | B0 | localisation miss | changed the LaTeX parser; the brackets go missing in the string printer |
| sympy__sympy-21612 | B1 | localisation miss | changed the LaTeX parser; the brackets go missing in the string printer |
| sympy__sympy-21612 | B2 | budget or loop | first edit in the last five steps; its unsubmitted change resolves the task |
| sympy__sympy-24562 | B1 | incomplete fix | handles `'100'` as the denominator, crashes on `'1.5'` |
| sympy__sympy-24562 | B2 | incomplete fix | handles `'100'` as the denominator, crashes on `'1.5'` |

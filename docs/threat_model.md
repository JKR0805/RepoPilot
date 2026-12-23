# Threat model

**Untrusted:** the issue text and repository contents (they may carry instructions), and every
tool argument the model produces.

**Assets:** the host filesystem, API keys, benchmark integrity, the integrity of the patch.

| Surface | Control | Tested in |
|---|---|---|
| Tool arguments | Typed schemas; unknown tool or field refused before the sandbox is touched | `test_registry.py` |
| Paths | Prefix check before and after `realpath`; `.git` refused | `test_guards.py`, `escape/` |
| Commands | No shell tool; argv lists; test selectors validated | `test_tools_tests.py` |
| Network | `network_mode=none` | `escape/` |
| Credentials | Never passed to the container; removed from the harness environment | `escape/`, `test_predictions.py` |
| Host filesystem | No mounts, no Docker socket, no capabilities | `escape/` |
| Resources | Memory, CPU, process and time limits | `escape/` |
| Test tampering | Strict mode refuses edits to test paths; the reviewer flags them | `test_tools_edit.py` |
| Answer leakage | Gold fields never enter `Task`, prompts, trace or container | `test_leakage.py` |
| Telemetry | LangSmith forced off | `test_orchestrator.py` |

**Out of scope:** container-escape exploits.

**Residual risks**

- Code in the repository runs as root inside the container when tests run.
- The test-path rule is by name. A test file outside those patterns can be edited.
- Traces hold repository contents. Keep `runs/` private.
- The benchmark image may hold history or packages that hint at the fix; this is not audited.

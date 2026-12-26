"""JSON schemas of the tools, in OpenAI function-calling format."""

import hashlib
import json
from typing import Any


def _tool(
    name: str, description: str, properties: dict[str, Any], required: list[str]
) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
                "additionalProperties": False,
            },
        },
    }


_STR: dict[str, Any] = {"type": "string"}

TOOL_SPECS: list[dict[str, Any]] = [
    _tool(
        "list_files",
        "List files and directories under a path in the repository.",
        {
            "path": {"type": "string", "default": "."},
            "depth": {"type": "integer", "minimum": 1, "maximum": 4, "default": 2},
        },
        [],
    ),
    _tool(
        "search_text",
        "Search file contents. Returns file:line:text. The pattern is matched as literal text, "
        "then as a regular expression if that finds nothing. Set fixed to false to skip the first.",
        {
            "pattern": {"type": "string", "minLength": 1, "maxLength": 200},
            "path": {"type": "string", "default": "."},
            "fixed": {"type": "boolean", "default": True},
            "include": {
                "type": "string",
                "description": "Only search files with a name like this, for example *.py",
            },
        },
        ["pattern"],
    ),
    _tool(
        "find_symbol",
        "Find where a Python function, class or module-level name is defined.",
        {"name": {"type": "string", "pattern": "^[A-Za-z_][A-Za-z0-9_]{0,99}$"}},
        ["name"],
    ),
    _tool(
        "read_range",
        "Read numbered lines of a file. At most 300 lines per call; default is 200.",
        {
            "path": _STR,
            "start": {"type": "integer", "minimum": 1, "default": 1},
            "end": {"type": "integer", "minimum": 1},
        },
        ["path"],
    ),
    _tool(
        "apply_edit",
        "Replace `old` with `new` in a file. `old` must occur exactly once. "
        "An empty `old` creates a new file.",
        {"path": _STR, "old": _STR, "new": _STR},
        ["path", "old", "new"],
    ),
    _tool(
        "run_tests",
        "Run the tests you name with the repository's test command. Name the few that matter; "
        "the whole suite is refused. The task message says how tests are named here.",
        {"selectors": {"type": "array", "items": _STR, "minItems": 1, "maxItems": 10}},
        ["selectors"],
    ),
    _tool(
        "run_python",
        "Run a short Python script in the repository's environment, for example to reproduce the "
        "issue. Print what you want to see. Changes it makes to repository files are undone; use "
        "apply_edit to change the code.",
        {"code": {"type": "string", "minLength": 1, "maxLength": 20000}},
        ["code"],
    ),
    _tool("show_diff", "Show the diff of your changes so far.", {}, []),
    _tool(
        "finish",
        "End the task with a short summary of what you did.",
        {"summary": _STR},
        ["summary"],
    ),
]


def tool_schema_hash() -> str:
    canonical = json.dumps(TOOL_SPECS, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()

from pathlib import Path

from helpers import Tools


def test_search_finds_definition(tools: Tools) -> None:
    assert "calc/ops.py:1:def add(a, b):" in tools("search_text", pattern="def add").output


def test_dash_pattern_is_not_an_option(tools: Tools, repo: Path) -> None:
    (repo / "flags.txt").write_text("use --version here\n")
    result = tools("search_text", pattern="--version")
    assert result.ok and "flags.txt:1:use --version here" in result.output


def test_no_matches(tools: Tools) -> None:
    literal = tools("search_text", pattern="zzz_absent").output
    assert literal.startswith("[no matches]") and "literal text" in literal
    assert tools("search_text", pattern="zzz_absent", fixed=False).output == "[no matches]"


def test_find_symbol(tools: Tools) -> None:
    assert "calc/ops.py:1:" in tools("find_symbol", name="add").output
    assert not tools("find_symbol", name="a b").ok

from pathlib import Path

from check_no_comments import violations


def write_source(tmp_path: Path, source: str) -> Path:
    path = tmp_path / "module.py"
    path.write_text(source)
    return path


def test_clean_code_passes(tmp_path: Path) -> None:
    path = write_source(tmp_path, "def total(prices: list[int]) -> int:\n    return sum(prices)\n")
    assert violations(path) == []


def test_inline_comment_is_reported(tmp_path: Path) -> None:
    path = write_source(tmp_path, "rate = 0.2  # tech cap\n")
    assert violations(path) == [f"{path}:1: comment"]


def test_function_docstring_is_reported(tmp_path: Path) -> None:
    path = write_source(tmp_path, 'def run() -> None:\n    """Runs."""\n')
    assert violations(path) == [f"{path}:2: docstring"]


def test_module_and_class_docstrings_are_reported(tmp_path: Path) -> None:
    path = write_source(tmp_path, '"""Module."""\nclass Order:\n    """Order."""\n')
    assert sorted(violations(path)) == [f"{path}:1: docstring", f"{path}:3: docstring"]


def test_hash_inside_string_is_not_a_comment(tmp_path: Path) -> None:
    path = write_source(tmp_path, 'channel = "#trading"\n')
    assert violations(path) == []


def test_tool_directives_are_allowed(tmp_path: Path) -> None:
    source = (
        "#!/usr/bin/env python3\nimport os  # noqa: F401\nvalue = os.sep  # type: ignore[misc]\n"
    )
    path = write_source(tmp_path, source)
    assert violations(path) == []

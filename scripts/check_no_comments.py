import ast
import io
import subprocess
import sys
import tokenize
from pathlib import Path

TOOL_DIRECTIVES = ("#!", "# type:", "# noqa", "# pragma:")


def tracked_python_files() -> list[Path]:
    listing = subprocess.run(
        ["git", "ls-files", "*.py"], capture_output=True, text=True, check=True
    )
    return [Path(line) for line in listing.stdout.splitlines() if line]


def comment_lines(source: str) -> list[int]:
    tokens = tokenize.generate_tokens(io.StringIO(source).readline)
    return [
        token.start[0]
        for token in tokens
        if token.type == tokenize.COMMENT and not token.string.startswith(TOOL_DIRECTIVES)
    ]


def docstring_lines(source: str) -> list[int]:
    documentable = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    return [
        node.body[0].lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, documentable) and ast.get_docstring(node) is not None
    ]


def violations(path: Path) -> list[str]:
    source = path.read_text()
    found = [f"{path}:{line}: comment" for line in comment_lines(source)]
    found += [f"{path}:{line}: docstring" for line in docstring_lines(source)]
    return found


def main() -> int:
    found = [item for path in tracked_python_files() for item in violations(path)]
    print("\n".join(found) or "No comments or docstrings found.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())

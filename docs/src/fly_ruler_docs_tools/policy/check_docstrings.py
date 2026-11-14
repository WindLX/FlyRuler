"""全仓 docstring 风格检查（`.py` 与 `.pyi`）。

检查项：

- 正文用 Markdown：没有 RST 指令、RST 字段、RST 字面块或 numpy 风格下划线残留。
- section 关键字用英文 Google 风格（`Args:`、`Returns:`、`Raises:`、`Attributes:`、
  `Note:`、`Examples:`…），出现未知关键字即失败。
- 摘要提示（不失败）：摘要应为中文且不超过 60 字，便于生成器渲染成一行概述。

扫描范围是 git 管理的 Python 文件（含各 submodule），并覆盖未跟踪的新文件；
没有 git 时退回遍历工作树。

由 `fr-docs-dev check-docstrings` 调用；`--report` 只打印清单，始终返回 0。
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

from ..paths import REPO_ROOT
from .style_rules import has_cjk, style_issues

SKIPPED_DIRECTORIES = frozenset(
    {
        ".git",
        ".mypy_cache",
        ".ruff_cache",
        ".venv",
        "__pycache__",
        "archive",
        "build",
        "dist",
        "node_modules",
        "target",
    }
)
SKIPPED_PATH_PARTS = ("docs/.vitepress", "docs/node_modules")
MAX_SUMMARY_CHARACTERS = 60


def repository_roots() -> list[Path]:
    """Return the repository root plus every submodule root."""
    roots = [REPO_ROOT]
    result = subprocess.run(
        [
            "git",
            "-C",
            str(REPO_ROOT),
            "config",
            "--file",
            ".gitmodules",
            "--get-regexp",
            r"^submodule\..*\.path$",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    for line in result.stdout.splitlines():
        _, _, path = line.partition(" ")
        if path.strip():
            roots.append(REPO_ROOT / path.strip())
    return roots


def tracked_files(root: Path) -> list[str]:
    """Return the git-managed Python files of one repository."""
    result = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            "*.py",
            "*.pyi",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return []
    return [name for name in result.stdout.split("\0") if name]


def walked_files() -> list[Path]:
    """Fallback for machines without git: walk the tree, pruning generated output."""
    files: list[Path] = []
    for path in sorted(REPO_ROOT.rglob("*")):
        if path.suffix not in {".py", ".pyi"} or not path.is_file():
            continue
        relative = path.relative_to(REPO_ROOT)
        if SKIPPED_DIRECTORIES.intersection(relative.parts):
            continue
        if any(part.startswith(".") for part in relative.parts[:-1]):
            continue
        if any(str(relative).startswith(part) for part in SKIPPED_PATH_PARTS):
            continue
        files.append(path)
    return files


def python_files() -> list[Path]:
    """Return every Python source file that the style gate scans."""
    files: list[Path] = []
    for root in repository_roots():
        if not root.exists():
            continue
        for name in tracked_files(root):
            path = root / name
            if path.is_file():
                files.append(path)
    if not files:
        files = walked_files()
    return sorted(set(files))


def walk_docstrings(
    tree: ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
    prefix: str = "",
) -> list[
    tuple[str, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef]
]:
    """Return `(限定名, 节点)` pairs for a module tree."""
    nodes: list[
        tuple[str, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef]
    ] = []
    if isinstance(tree, ast.Module):
        nodes.append((prefix, tree))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = f"{prefix}.{node.name}" if prefix else node.name
            nodes.append((name, node))
            nodes += walk_docstrings(node, name)
    return nodes


def scan_file(path: Path) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Return the failures and warnings of one file."""
    failures: dict[str, list[str]] = {}
    warnings: dict[str, list[str]] = {}
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError as error:
        return {str(path.relative_to(REPO_ROOT)): [f"无法解析：{error.msg}"]}, {}
    relative = path.relative_to(REPO_ROOT)
    for qualname, node in walk_docstrings(tree):
        docstring = ast.get_docstring(node, clean=False)
        if docstring is None:
            continue
        key = f"{relative}::{qualname or '<module>'}"
        issues = style_issues(docstring)
        if issues:
            failures[key] = issues
        summary = next(
            (line.strip() for line in docstring.splitlines() if line.strip()), ""
        )
        if summary and not has_cjk(summary):
            warnings.setdefault(key, []).append("摘要不是中文")
        if len(summary) > MAX_SUMMARY_CHARACTERS:
            warnings.setdefault(key, []).append(
                f"摘要超过 {MAX_SUMMARY_CHARACTERS} 字（{len(summary)}）"
            )
    return failures, warnings


def collect() -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Return every failure and warning in the repository."""
    failures: dict[str, list[str]] = {}
    warnings: dict[str, list[str]] = {}
    for path in python_files():
        file_failures, file_warnings = scan_file(path)
        failures.update(file_failures)
        for key, value in file_warnings.items():
            warnings.setdefault(key, []).extend(value)
    return failures, warnings


def run(*, report: bool) -> int:
    """Run the gate and report the result.

    Args:
        report: 只打印问题清单并返回 0，不把问题当成失败。

    Returns:
        0 表示通过（或报告模式），1 表示发现风格问题。
    """
    failures, warnings = collect()
    if report:
        for key in sorted(failures):
            print(key, "::", "，".join(failures[key]))
        print(f"风格问题 {len(failures)} 处")
        print(f"提示 {len(warnings)} 处（摘要语言与长度，不阻断）")
        return 0
    for key in sorted(failures):
        print(key, "::", "，".join(failures[key]), file=sys.stderr)
    if failures:
        print(
            f"docstring 风格门禁失败：问题 {len(failures)} 处。"
            "改写为 Markdown + Google 关键字后重跑。",
            file=sys.stderr,
        )
        return 1
    print(f"docstring 风格门禁通过：问题 0 处（摘要提示 {len(warnings)} 处，不阻断）")
    return 0

#!/usr/bin/env python3
"""全仓 docstring 风格检查（`.py` 与 `.pyi`）。

检查项：

- 正文用 Markdown：没有 RST 指令、RST 字段、RST 字面块或 numpy 风格下划线残留。
- section 关键字用英文 Google 风格（`Args:`、`Returns:`、`Raises:`、`Attributes:`、
  `Note:`、`Examples:`…），出现未知关键字即失败。
- 摘要提示（不失败）：摘要应为中文且不超过 60 字，便于生成器渲染成一行概述。

已经存在但尚未重写的缺口记录在基线文件里（默认 `scripts/docstring_style_baseline.txt`），
只报“基线之外”的新问题，随各子事项重写逐步删条目。

用法：

    .venv/bin/python docs/scripts/check_docstrings.py             # 门禁模式
    .venv/bin/python docs/scripts/check_docstrings.py --report    # 只报告，不失败
    .venv/bin/python docs/scripts/check_docstrings.py --update-baseline
"""

from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _docstring_rules as rules

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE = Path(__file__).resolve().parent / "docstring_style_baseline.txt"
BASELINE_HEADER = (
    "已知 docstring 风格缺口：`文件路径::限定名`，随各子事项重写删条目，最终清空。"
)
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


def has_cjk(text: str) -> bool:
    """Return whether a text contains CJK characters."""
    return any("\u4e00" <= character <= "\u9fff" for character in text)


def walk_docstrings(tree: ast.AST, prefix: str = "") -> list[tuple[str, str]]:
    """Return `(限定名, docstring)` pairs for a module tree."""
    nodes: list[tuple[str, ast.AST]] = []
    if isinstance(tree, ast.Module):
        nodes.append((prefix, tree))
    for node in getattr(tree, "body", []):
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
        issues = rules.style_issues(docstring)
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


def main() -> int:
    """Run the gate and report the result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--report", action="store_true", help="只打印问题清单，始终返回 0"
    )
    parser.add_argument(
        "--update-baseline", action="store_true", help="把当前缺口写入基线文件"
    )
    parser.add_argument("--baseline", type=Path, default=BASELINE, help="基线文件路径")
    arguments = parser.parse_args()

    failures, warnings = collect()
    if arguments.update_baseline:
        rules.write_baseline(arguments.baseline, failures.keys(), BASELINE_HEADER)
        print(
            f"已写入基线：{arguments.baseline}（{len(failures)} 处，{len(warnings)} 条提示）"
        )
        return 0

    baseline = rules.load_baseline(arguments.baseline)
    known = {
        key: value for key, value in failures.items() if rules.covered(baseline, key)
    }
    new = {
        key: value
        for key, value in failures.items()
        if not rules.covered(baseline, key)
    }
    if arguments.report:
        for key in sorted(failures):
            print(key, "::", "，".join(failures[key]))
        print(f"风格问题 {len(failures)} 处（已知 {len(known)}，新增 {len(new)}）")
        print(f"提示 {len(warnings)} 处（摘要语言与长度，不阻断）")
        return 0
    for key in sorted(new):
        print(key, "::", "，".join(new[key]), file=sys.stderr)
    if new:
        print(
            f"docstring 风格门禁失败：新增问题 {len(new)} 处（已知 {len(known)} 处）。"
            "改写为 Markdown + Google 关键字，或确认后执行 --update-baseline。",
            file=sys.stderr,
        )
        return 1
    print(
        f"docstring 风格门禁通过：新增问题 0 处（已知 {len(known)} 处，"
        f"摘要提示 {len(warnings)} 处）"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

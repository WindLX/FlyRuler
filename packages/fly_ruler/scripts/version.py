#!/usr/bin/env python3
"""统一管理 FlyRuler core/std 与 Graph、Plot 的发布版本。

版本散落在 Python 包元数据、Rust crate、两个锁文件、Graph/Plot 的 package.json、
deno.jsonc、运行时配置、version.json 以及安装示例里。本脚本把它们的读写收在一处：

- ``show`` 只读盘点每个来源的当前取值，并列出 CI 与前端声明的工具版本；
- ``check`` 校验所有来源一致，发布流水线可用 ``--expect`` 对照 tag 名称；
- ``set`` 一次写入全部来源，不做提交、打标签或上传。

Examples:
    ```bash
    scripts/version.py show
    scripts/version.py check --expect v0.2.0
    scripts/version.py set 0.2.0 --dry-run
    ```
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
SEMVER_RE = re.compile(
    r"^v?(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
    r"(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?$"
)
_PACKAGE_BLOCK_RE = re.compile(r"(?ms)^\[\[package\]\]\n.*?(?=^\[\[package\]\]|\Z)")


@dataclass(frozen=True)
class Source:
    """一个携带发布版本的版本来源。

    Attributes:
        label: 报告中显示的来源名称。
        path: 文件绝对路径。
        kind: 取值方式，决定读取与写回的实现。
        package: 锁文件里需要匹配的包名，仅对 ``cargo_lock``/``uv_lock`` 有意义。
    """

    label: str
    path: Path
    kind: str
    package: str = ""

    def read(self) -> str:
        """读取该来源当前的版本字符串。

        Returns:
            文件里记录的版本号。

        Raises:
            RuntimeError: 文件不存在或找不到版本字段。
        """
        text = self._text()
        if self.kind == "toml_project":
            return str(tomllib.loads(text)["project"]["version"])
        if self.kind == "toml_package":
            return str(tomllib.loads(text)["package"]["version"])
        if self.kind in {"cargo_lock", "uv_lock"}:
            return lock_version(text, self.package)
        if self.kind == "json":
            return str(json.loads(text)["version"])
        if self.kind == "jsonc":
            match = re.search(r'(?m)^\s*"version"\s*:\s*"([^"]+)"', text)
            if not match:
                raise RuntimeError(f"{self.label}: no version field")
            return match.group(1)
        if self.kind == "readme":
            match = re.search(r"--version v?([0-9][^\s`\"']*)", text)
            if not match:
                raise RuntimeError(f"{self.label}: no --version snippet")
            return match.group(1)
        raise RuntimeError(f"{self.label}: unknown kind {self.kind!r}")

    def render(self, new_version: str) -> str:
        """生成把版本改为 ``new_version`` 后的文件内容。

        Args:
            new_version: 新的语义化版本号。

        Returns:
            写入后的完整文件内容。
        """
        text = self._text()
        if self.kind in {"toml_project", "toml_package"}:
            return re.sub(
                r'(?m)^version\s*=\s*"[^"]*"',
                f'version = "{new_version}"',
                text,
                count=1,
            )
        if self.kind in {"cargo_lock", "uv_lock"}:
            return replace_lock_version(text, self.package, new_version)
        if self.kind == "json":
            payload = json.loads(text)
            payload["version"] = new_version
            suffix = "\n" if text.endswith("\n") else ""
            return json.dumps(payload, ensure_ascii=False, indent=2) + suffix
        if self.kind == "jsonc":
            return re.sub(
                r'(?m)^(\s*"version"\s*:\s*")[^"]*(")',
                rf"\g<1>{new_version}\g<2>",
                text,
                count=1,
            )
        if self.kind == "readme":
            return re.sub(
                r"(--version v?)[0-9][^\s`\"']*",
                rf"\g<1>{new_version}",
                text,
                count=1,
            )
        raise RuntimeError(f"{self.label}: unknown kind {self.kind!r}")

    def _text(self) -> str:
        """读取来源文件文本。

        Returns:
            文件完整内容。

        Raises:
            RuntimeError: 文件不存在。
        """
        if not self.path.exists():
            raise RuntimeError(f"{self.label}: missing file {self.path}")
        return self.path.read_text(encoding="utf-8")


def sources() -> list[Source]:
    """列出全部发行版本来源。

    Returns:
        按发布链路顺序排列的来源列表。
    """
    return [
        Source("pyproject.toml", ROOT / "pyproject.toml", "toml_project"),
        Source("rust/Cargo.toml", ROOT / "rust" / "Cargo.toml", "toml_package"),
        Source(
            "rust/Cargo.lock",
            ROOT / "rust" / "Cargo.lock",
            "cargo_lock",
            package="fly_ruler_core",
        ),
        Source("uv.lock", REPO / "uv.lock", "uv_lock", package="fly-ruler"),
        Source("graph/package.json", ROOT / "graph" / "package.json", "json"),
        Source("graph/deno.jsonc", ROOT / "graph" / "deno.jsonc", "jsonc"),
        Source(
            "graph/deno.runtime.jsonc",
            ROOT / "graph" / "deno.runtime.jsonc",
            "jsonc",
        ),
        Source("graph/version.json", ROOT / "graph" / "version.json", "json"),
        Source("plot/package.json", ROOT / "plot" / "package.json", "json"),
        Source("plot/deno.jsonc", ROOT / "plot" / "deno.jsonc", "jsonc"),
        Source(
            "plot/deno.runtime.jsonc",
            ROOT / "plot" / "deno.runtime.jsonc",
            "jsonc",
        ),
        Source("plot/version.json", ROOT / "plot" / "version.json", "json"),
        Source("graph/README.md", ROOT / "graph" / "README.md", "readme"),
        Source("plot/README.md", ROOT / "plot" / "README.md", "readme"),
        Source("studio/package.json", ROOT / "studio" / "package.json", "json"),
        Source("studio/deno.jsonc", ROOT / "studio" / "deno.jsonc", "jsonc"),
        Source(
            "studio/deno.runtime.jsonc",
            ROOT / "studio" / "deno.runtime.jsonc",
            "jsonc",
        ),
        Source("studio/version.json", ROOT / "studio" / "version.json", "json"),
        Source("studio/README.md", ROOT / "studio" / "README.md", "readme"),
    ]


def lock_version(text: str, package: str) -> str:
    """读取锁文件中指定包的版本。

    Args:
        text: 锁文件完整内容。
        package: 需要匹配的包名。

    Returns:
        该包记录的版本号。

    Raises:
        RuntimeError: 找不到该包，或命中多条记录。
    """
    found = [
        match.group(1)
        for match in (
            re.search(r'(?m)^version = "([^"]+)"', block.group(0))
            for block in _PACKAGE_BLOCK_RE.finditer(text)
            if re.search(rf'(?m)^name = "{re.escape(package)}"$', block.group(0))
        )
        if match
    ]
    if len(found) != 1:
        raise RuntimeError(f"{package}: expected 1 locked entry, found {len(found)}")
    return found[0]


def replace_lock_version(text: str, package: str, new_version: str) -> str:
    """替换锁文件中指定包的版本字段。

    Args:
        text: 锁文件完整内容。
        package: 需要匹配的包名。
        new_version: 新的语义化版本号。

    Returns:
        替换后的锁文件内容。
    """

    def replace_block(match: re.Match[str]) -> str:
        block = match.group(0)
        if not re.search(rf'(?m)^name = "{re.escape(package)}"$', block):
            return block
        return re.sub(
            r'(?m)^version = "[^"]+"$',
            f'version = "{new_version}"',
            block,
            count=1,
        )

    return _PACKAGE_BLOCK_RE.sub(replace_block, text)


def tool_versions() -> list[tuple[str, str, str]]:
    """收集前端与 CI 声明的工具版本，用于发布前的人工核对。

    只读实现：正则表达式从 GitHub workflow 与 package.json 里抽取 pin，
    结果不作为版本一致性判据。

    Returns:
        每项为 ``(工具, 版本, 来源)`` 的三元组列表。
    """
    found: list[tuple[str, str, str]] = []
    for tool, path in (
        ("pnpm（Graph）", ROOT / "graph" / "package.json"),
        ("pnpm（Plot）", ROOT / "plot" / "package.json"),
        ("pnpm（Studio）", ROOT / "studio" / "package.json"),
    ):
        if not path.exists():
            continue
        manager = json.loads(path.read_text(encoding="utf-8")).get("packageManager")
        if isinstance(manager, str) and "@" in manager:
            found.append((tool, manager.split("@", 1)[1], "packageManager"))
    pinned = r'uses:\s*{action}@\S+\s*\n\s*with:\s*\n\s*version:\s*"([^"]+)"'
    patterns = {
        "node": r'node-version:\s*"([^"]+)"',
        "deno": r'deno-version:\s*"([^"]+)"',
        "uv": pinned.format(action="astral-sh/setup-uv"),
        "pnpm（CI）": pinned.format(action="pnpm/action-setup"),
        "maturin": r"maturin-version:\s*(v[0-9.]+)",
        "just": r"cargo install just --locked --version ([0-9.]+)",
    }
    workflow_dir = REPO / ".github" / "workflows"
    workflows = sorted(workflow_dir.glob("*.yml")) if workflow_dir.is_dir() else []
    for tool, pattern in patterns.items():
        seen: list[str] = []
        for workflow in workflows:
            for value in re.findall(pattern, workflow.read_text(encoding="utf-8")):
                if value not in seen:
                    seen.append(value)
        for value in seen:
            found.append((tool, value, ".github/workflows"))
    return found


def run_show(as_json: bool = False) -> int:
    """打印所有版本来源与工具版本。

    Args:
        as_json: 为 ``True`` 时输出 JSON，否则输出人类可读文本。

    Returns:
        进程退出码，始终为 ``0``。
    """
    values: list[tuple[Source, str]] = []
    for source in sources():
        try:
            value = source.read()
        except (RuntimeError, KeyError, tomllib.TOMLDecodeError):
            values.append((source, "<unknown>"))
            continue
        values.append((source, value))
    read_values = sorted({value for _, value in values if value != "<unknown>"})
    consistent = len(read_values) == 1
    locks = (
        "graph/pnpm-lock.yaml",
        "graph/deno.lock",
        "plot/pnpm-lock.yaml",
        "plot/deno.lock",
        "studio/pnpm-lock.yaml",
        "studio/deno.lock",
    )
    tools = tool_versions()
    if as_json:
        print(
            json.dumps(
                {
                    "consistent": consistent,
                    "version": read_values[0] if consistent else None,
                    "sources": [
                        {
                            "name": source.label,
                            "path": display(source),
                            "value": value,
                        }
                        for source, value in values
                    ],
                    "locks_without_project_version": list(locks),
                    "tools": [
                        {"tool": tool, "value": value, "source": origin}
                        for tool, value, origin in tools
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print("发布版本来源：")
    for source, value in values:
        print(f"  {source.label:<26} {value}")
    if not consistent:
        print(f"\n不一致：{'、'.join(read_values)}", file=sys.stderr)
    print("\n不记录项目版本的锁文件（已核实）：")
    for relative in locks:
        print(f"  {relative}")
    tools = tool_versions()
    print("\n工具版本（只读，来自 package.json 与 workflow pin）：")
    for tool, value, origin in tools:
        print(f"  {tool:<14} {value:<12} {origin}")
    return 0


def run_check(expected: str | None) -> int:
    """校验所有来源一致，并在给定 ``--expect`` 时对照期望版本。

    Args:
        expected: 发布 tag 对应的期望版本，``None`` 表示不比较。

    Returns:
        一致时为 ``0``，否则为 ``1``。
    """
    wanted = normalize_version(expected) if expected else None
    values: dict[str, str] = {}
    problems: list[str] = []
    for source in sources():
        try:
            values[source.label] = source.read()
        except (RuntimeError, KeyError, tomllib.TOMLDecodeError) as error:
            problems.append(str(error))
    if values:
        unique = sorted(set(values.values()))
        if len(unique) != 1:
            problems.append(
                "版本源不一致："
                + "、".join(
                    f"{label}={value}" for label, value in sorted(values.items())
                )
            )
        elif wanted is not None and unique[0] != wanted:
            problems.append(f"期望版本 {wanted}，实际 {unique[0]}")
    if problems:
        for problem in problems:
            print(f"版本检查失败：{problem}", file=sys.stderr)
        return 1
    current = next(iter(values.values()))
    suffix = f"（匹配 --expect {wanted}）" if wanted else ""
    print(f"版本一致：{current}{suffix}，共 {len(values)} 处来源")
    return 0


def run_set(version: str, *, dry_run: bool, locks: bool, docs: bool) -> int:
    """把所有版本源写为给定版本。

    Args:
        version: 目标版本，可带前导 ``v``。
        dry_run: 为 ``True`` 时只列出将变化的文件。
        locks: 为 ``False`` 时跳过两个锁文件。
        docs: 为 ``False`` 时跳过安装示例里的版本片段。

    Returns:
        进程退出码，成功时为 ``0``。
    """
    new_version = normalize_version(version)
    skipped = set()
    if not locks:
        skipped |= {"rust/Cargo.lock", "uv.lock"}
    if not docs:
        skipped |= {"graph/README.md", "plot/README.md", "studio/README.md"}
    pending: list[tuple[Source, str]] = []
    for source in sources():
        if source.label in skipped:
            continue
        try:
            if source.read() != new_version:
                pending.append((source, source.render(new_version)))
        except (RuntimeError, KeyError, tomllib.TOMLDecodeError) as error:
            print(f"版本更新失败：{error}", file=sys.stderr)
            return 1
    if not pending:
        print(f"版本已是 {new_version}，无需修改")
        return 0
    if dry_run:
        print(f"[dry-run] 版本将更新为 {new_version}，涉及 {len(pending)} 个文件：")
        for source, _ in pending:
            print(f"  {display(source)}")
        return 0
    for source, after in pending:
        source.path.write_text(after, encoding="utf-8")
    print(f"已把 {len(pending)} 个文件的版本更新为 {new_version}：")
    for source, _ in pending:
        print(f"  {display(source)}")
    print()
    print("建议的后续命令：")
    print(
        "  cargo metadata --manifest-path rust/Cargo.toml --format-version 1 >/dev/null"
    )
    print("  uv lock")
    print("  cd graph && pnpm install --lockfile-only")
    print("  cd plot && pnpm install --lockfile-only")
    print("  cd studio && pnpm install --lockfile-only")
    return 0


def display(source: Source) -> str:
    """把来源路径渲染成相对仓库根的显示名。

    Args:
        source: 版本来源。

    Returns:
        相对仓库根的路径，必要时带来源标签。
    """
    try:
        return str(source.path.relative_to(REPO))
    except ValueError:
        return source.label


def normalize_version(raw: str) -> str:
    """校验语义化版本并去掉可选的前导 ``v``。

    Args:
        raw: 用户输入的版本字符串。

    Returns:
        不含前导 ``v`` 的版本号。

    Raises:
        ValueError: 输入不是合法语义化版本。
    """
    value = raw.strip()
    if not SEMVER_RE.match(value):
        raise ValueError(f"非法语义化版本 {raw!r}")
    return value[1:] if value.startswith("v") else value


def main(argv: list[str] | None = None) -> int:
    """解析命令行并分派到 ``show``/``check``/``set``。

    Args:
        argv: 命令行参数，``None`` 时取 ``sys.argv[1:]``。

    Returns:
        进程退出码。
    """
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    show = subparsers.add_parser("show", help="列出全部版本来源与工具版本")
    show.add_argument("--json", action="store_true", help="以 JSON 输出")
    check = subparsers.add_parser("check", help="校验版本一致")
    check.add_argument("--expect", help="发布 tag 对应的期望版本，可带前导 v")
    setter = subparsers.add_parser("set", help="把全部版本源写为目标版本")
    setter.add_argument("version", help="目标语义化版本，可带前导 v")
    setter.add_argument("--dry-run", action="store_true", help="只列出将变化的文件")
    setter.add_argument("--no-locks", action="store_true", help="不更新两个锁文件")
    setter.add_argument("--no-docs", action="store_true", help="不更新安装示例片段")
    args = parser.parse_args(argv)
    try:
        if args.command == "show":
            return run_show(as_json=args.json)
        if args.command == "check":
            return run_check(args.expect)
        return run_set(
            args.version,
            dry_run=args.dry_run,
            locks=not args.no_locks,
            docs=not args.no_docs,
        )
    except ValueError as error:
        print(f"版本检查失败：{error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

"""`fr-docs` 命令行入口。

子命令：

- `gen-api`：重新生成 `docs/api`，并用仓库的 prettier 配置格式化。
- `check-api`：检查 API 参考覆盖的每个公开对象，docstring 是否完整可渲染。
- `check-docstrings`：全仓 `.py`/`.pyi` 的 Markdown 与 Google 风格检查。
- `api-drift`：把生成结果写到临时目录，与签入的 `docs/api` 逐字节比较。
- `snippets`：执行正式页面引用的 `packages/fly_ruler/examples` 下的示例脚本。

退出码：0 通过，1 发现缺口，2 依赖的外部工具缺失或调用失败。
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from .errors import ToolUnavailableError
from .paths import API_DIR
from .policy import check_docstrings
from .reference import check_api_docs, check_api_drift, generate_all
from .reference.packages import PACKAGE_NAMES
from .runtime import snippets
from .site import prettier_write


def build_parser() -> argparse.ArgumentParser:
    """Return the `fr-docs` argument parser."""
    parser = argparse.ArgumentParser(prog="fr-docs", description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("gen-api", help="重新生成 docs/api")
    generate.add_argument("--output", type=Path, default=API_DIR, help="输出目录")
    generate.add_argument(
        "--packages",
        nargs="+",
        choices=(*PACKAGE_NAMES, "plot"),
        help="只生成指定 Python 包或 plot 脚本 API；默认全部",
    )
    generate.add_argument(
        "--no-format", action="store_true", help="跳过 prettier 格式化"
    )

    check_api = subparsers.add_parser("check-api", help="检查公开对象的 docstring")
    check_api.add_argument("--report", action="store_true", help="只报告，始终返回 0")

    check_style = subparsers.add_parser(
        "check-docstrings", help="检查全仓 docstring 风格"
    )
    check_style.add_argument("--report", action="store_true", help="只报告，始终返回 0")

    drift = subparsers.add_parser("api-drift", help="比较签入的 docs/api 与生成结果")
    drift.add_argument(
        "--packages",
        nargs="+",
        choices=(*PACKAGE_NAMES, "plot"),
        help="只比较指定 Python 包或 plot 脚本 API；默认全部",
    )

    run_snippets = subparsers.add_parser(
        "snippets", help="执行页面引用的 core/std 教学源"
    )
    run_snippets.add_argument("pattern", nargs="?", help="只执行路径含该片段的脚本")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run one `fr-docs` subcommand and return its exit code."""
    arguments = build_parser().parse_args(argv)
    try:
        if arguments.command == "gen-api":
            generate_all(arguments.output, packages=arguments.packages)
            if not arguments.no_format:
                prettier_write([arguments.output])
            return 0
        if arguments.command == "check-api":
            return check_api_docs(report=arguments.report)
        if arguments.command == "check-docstrings":
            return check_docstrings.run(report=arguments.report)
        if arguments.command == "api-drift":
            return check_api_drift(packages=arguments.packages)
        return snippets.run(arguments.pattern)
    except ToolUnavailableError as error:
        print(error, file=sys.stderr)
        return error.exit_code


if __name__ == "__main__":
    raise SystemExit(main())

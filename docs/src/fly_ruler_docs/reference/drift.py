"""校验签入的 `docs/api` 与当前源码生成的结果一致。

生成到临时目录，复用 `just api` 的同一套格式化入口，再逐字节比较两棵树；
`api/index.md` 是人工导航页，不参与比较。

由 `fr-docs api-drift` 调用。
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory

from ..paths import API_DIR
from ..site import prettier_write
from .generate import generate_all
from .packages import selected_packages

#: 人工维护、不由生成器产出的页面。
MANUAL_PAGES: frozenset[Path] = frozenset({Path("index.md")})


def compare_api_trees(
    expected: Path,
    generated: Path,
    *,
    manual_pages: frozenset[Path] = MANUAL_PAGES,
) -> list[str]:
    """Return byte-level differences between checked-in and generated API pages.

    Args:
        expected: 签入的 `docs/api` 目录。
        generated: 本次生成的目录。
        manual_pages: 不参与比较的相对路径。

    Returns:
        差异描述列表，空列表表示两棵树逐字节一致。
    """
    expected_files = {
        path.relative_to(expected): path
        for path in expected.rglob("*")
        if path.is_file() and path.relative_to(expected) not in manual_pages
    }
    generated_files = {
        path.relative_to(generated): path
        for path in generated.rglob("*")
        if path.is_file() and path.relative_to(generated) not in manual_pages
    }
    differences = [
        f"missing generated page: {path}"
        for path in sorted(expected_files.keys() - generated_files.keys())
    ]
    differences += [
        f"unexpected generated page: {path}"
        for path in sorted(generated_files.keys() - expected_files.keys())
    ]
    differences += [
        f"page contents differ: {path}"
        for path in sorted(expected_files.keys() & generated_files.keys())
        if expected_files[path].read_bytes() != generated_files[path].read_bytes()
    ]
    return differences


def run(packages: Sequence[str] | None = None) -> int:
    """Compare the checked-in API pages with freshly generated ones.

    Returns:
        0 表示一致，1 表示存在差异。
    """
    python_packages = (
        None if packages is None else [name for name in packages if name != "plot"]
    )
    selected = selected_packages(python_packages)
    with TemporaryDirectory() as temporary:
        generated = Path(temporary) / "api"
        generate_all(generated, packages=packages)
        prettier_write([generated])
        if packages is None:
            differences = compare_api_trees(API_DIR, generated)
        else:
            differences = [
                f"{directory}/{difference}"
                for _package, directory, _source in selected
                for difference in compare_api_trees(
                    API_DIR / directory,
                    generated / directory,
                    manual_pages=frozenset(),
                )
            ]
            if "plot" in packages:
                differences.extend(
                    f"plot/{difference}"
                    for difference in compare_api_trees(
                        API_DIR / "plot", generated / "plot", manual_pages=frozenset()
                    )
                )
    if differences:
        for difference in differences:
            print(difference, file=sys.stderr)
        print("api/ 与源码不一致：执行 just api 后提交生成结果", file=sys.stderr)
        return 1
    return 0

"""完整复制指定站点资源到 Python 包，Graph/Plot/Docs 共用。"""

import argparse
import shutil
from pathlib import Path


def main() -> None:
    """准备wheel/sdist的网页资源，不混入上次构建残留。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontend", choices=("graph", "plot", "docs"))
    name = parser.parse_args().frontend
    package = Path(__file__).resolve().parents[1]
    if name == "docs":
        source = package.parents[1] / "docs/.vitepress/dist"
        target = package / "python/fly_ruler_docs/_static"
    else:
        source = package / name / "dist"
        target = package / "python/fly_ruler_std/runtime" / name / "_static"
    if not (source / "index.html").is_file():
        raise FileNotFoundError(
            f"Run just build-{name} in packages/fly_ruler before preparing assets"
        )
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)


if __name__ == "__main__":
    main()

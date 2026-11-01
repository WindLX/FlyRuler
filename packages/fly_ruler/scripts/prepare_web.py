"""完整复制指定前端资源到Python包，Graph/Plot共用。"""

import argparse
import shutil
from pathlib import Path


def main() -> None:
    """准备wheel/sdist的网页资源，不混入上次构建残留。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontend", choices=("graph", "plot"))
    name = parser.parse_args().frontend
    package = Path(__file__).resolve().parents[1]
    source = package / name / "dist"
    if not (source / "index.html").is_file():
        raise FileNotFoundError(f"Run pnpm build in {name} before preparing assets")
    target = package / "python/fly_ruler_std/runtime" / name / "_static"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)


if __name__ == "__main__":
    main()

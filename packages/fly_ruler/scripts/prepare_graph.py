"""把前端构建资源完整复制到 Python 包，不允许收录上一次构建的残留文件。"""

import shutil
from pathlib import Path


def main() -> None:
    """准备 wheel/sdist 共用的 Graph 静态网页。"""
    package = Path(__file__).resolve().parents[1]
    source = package / "graph/dist"
    if not (source / "index.html").is_file():
        raise FileNotFoundError("Run pnpm build in graph before preparing assets")
    target = package / "python/fly_ruler_std/runtime/graph/_static"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)


if __name__ == "__main__":
    main()

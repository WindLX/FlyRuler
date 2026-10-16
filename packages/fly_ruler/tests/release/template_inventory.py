"""发行模板清单取自源码文件名；wheel、sdist 与 fixture 使用同一份清单。"""

from pathlib import Path

PYTHON_SOURCE = Path(__file__).resolve().parents[2] / "python"
CODEGEN_TEMPLATES = {
    path.relative_to(PYTHON_SOURCE).as_posix(): path
    for path in sorted((PYTHON_SOURCE / "fly_ruler_core/codegen").rglob("*.jinja2"))
}

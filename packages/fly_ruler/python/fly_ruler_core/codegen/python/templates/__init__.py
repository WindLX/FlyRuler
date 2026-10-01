"""生成的 Python 后端模块所用的 Jinja2 模板加载器。

模板就放在本目录，由 `jinja2.Environment` 加载，未定义变量会直接报错。
"""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

_TEMPLATE_DIR = Path(__file__).parent

_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)


def render(template_name: str, **context: object) -> str:
    """按文件名渲染模板。

    Args:
        template_name: 模板文件名，例如 `"discrete_fn.jinja2"`。
        **context: 传给模板的上下文变量。

    Returns:
        渲染后的源码文本。
    """
    tpl = _env.get_template(template_name)
    return tpl.render(**context)


__all__: list[str] = []

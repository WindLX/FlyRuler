"""Jinja2 loader for generated Python backend modules.

Templates are in this directory and are loaded via ``jinja2.Environment``.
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
    """Render a template by name (e.g. ``"discrete_fn.jinja2"``)."""
    tpl = _env.get_template(template_name)
    return tpl.render(**context)

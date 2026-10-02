"""Generate the FlyRuler API reference pages under ``docs/api``.

每个非私有模块一页：模块 docstring、公开成员索引，以及本页定义的对象。
对象按 Google 风格 section 渲染成签名、参数表、返回、异常、示例与实现位置；
类的运算符（``+``、``@``、``>>``…）汇总成一张运算符表。

Run from the repository root, then format the output:

    .venv/bin/python docs/scripts/gen_api_reference.py
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
from pathlib import Path
from typing import Final

from griffe import Alias, Attribute, Class, Function, GriffeLoader, Module, Object

DOCS_ROOT: Final = Path(__file__).resolve().parents[1]
REPO_ROOT: Final = DOCS_ROOT.parent
FLY_RULER_SOURCE: Final = REPO_ROOT / "packages" / "fly_ruler" / "python"

#: 每个条目是（导入名，docs/api 下的目录，源码搜索根）。
#: graph、plot、docs 是 Deno/TypeScript 程序，没有 Python 导入名，不在此列。
PACKAGES: Final[tuple[tuple[str, str, Path], ...]] = (
    ("fly_ruler_core", "core", FLY_RULER_SOURCE),
    ("fly_ruler_std", "std", FLY_RULER_SOURCE),
    ("fr_quad", "quad", REPO_ROOT / "models" / "fr_quad" / "src"),
    ("fr_gtm", "gtm", REPO_ROOT / "models" / "fr_gtm" / "src"),
    ("fr_f16", "f16", REPO_ROOT / "models" / "fr_f16" / "src"),
    ("fr_evtol", "evtol", REPO_ROOT / "models" / "fr_evtol" / "src"),
    (
        "fly_ruler_proto_python",
        "proto",
        REPO_ROOT / "packages" / "fly_ruler_proto" / "bindings" / "python" / "src",
    ),
    ("fly_stick", "fly_stick", REPO_ROOT / "packages" / "fly_stick" / "src"),
)


def all_source_roots() -> list[str]:
    """返回全部源码搜索根，供 griffe 解析跨包别名（例如模型包再导出标准块）。"""
    roots: list[str] = []
    for _, _, source in PACKAGES:
        text = str(source)
        if text not in roots:
            roots.append(text)
    return roots


def load_package_roots() -> dict[str, Module]:
    """一次加载全部包，返回导入名到根模块的映射。

    模型包会再导出 `fly_ruler_std` 的对象，共用一个 `GriffeLoader` 才能解析这些别名。
    """
    loader = GriffeLoader(
        search_paths=all_source_roots(),
        docstring_parser="google",
        allow_inspection=False,
    )
    roots: dict[str, Module] = {}
    for package, _, _ in PACKAGES:
        loaded = loader.load(package)
        roots[package] = loaded.target if isinstance(loaded, Alias) else loaded
    loader.resolve_aliases(implicit=False, external=None)
    return roots


KIND_LABELS: Final[dict[str, str]] = {
    "function": "函数",
    "class": "类",
    "attribute": "属性",
    "module": "模块",
    "type alias": "类型别名",
    "alias": "别名",
}
OPERATOR_SYMBOLS: Final[dict[str, str]] = {
    "__add__": "+",
    "__radd__": "+（右操作数）",
    "__sub__": "-",
    "__rsub__": "-（右操作数）",
    "__mul__": "*",
    "__rmul__": "*（右操作数）",
    "__truediv__": "/",
    "__rtruediv__": "/（右操作数）",
    "__matmul__": "@",
    "__rmatmul__": "@（右操作数）",
    "__pow__": "**",
    "__rpow__": "**（右操作数）",
    "__neg__": "取负",
    "__pos__": "取正",
    "__abs__": "绝对值",
    "__invert__": "按位取反",
    "__eq__": "==",
    "__ne__": "!=",
    "__lt__": "<",
    "__le__": "<=",
    "__gt__": ">",
    "__ge__": ">=",
    "__getitem__": "[]",
    "__setitem__": "[]=",
    "__delitem__": "del []",
    "__rshift__": ">>",
    "__lshift__": "<<",
    "__call__": "()",
    "__iter__": "迭代",
    "__next__": "next()",
    "__len__": "len()",
    "__contains__": "in",
    "__bool__": "布尔求值",
    "__hash__": "hash()",
    "__str__": "str()",
    "__repr__": "repr()",
    "__enter__": "with 进入",
    "__exit__": "with 退出",
}
NOTE: Final = (
    "> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，"
    "请勿手工编辑；重新生成执行 `just api`。"
)


def is_private(path: str) -> bool:
    """Return whether any segment of a dotted path is private."""
    return any(segment.startswith("_") for segment in path.split("."))


def collect_modules(module: Module, found: dict[str, Module]) -> None:
    """Index every module in the tree by dotted path."""
    found[module.path] = module
    for member in module.members.values():
        if isinstance(member, Module):
            collect_modules(member, found)


def has_std_public_entry(module: Module) -> bool:
    """Return whether a std entry or namespace leads to a public API."""
    if is_private(module.path):
        return False
    if module.exports is not None and module.exports:
        return True
    return module.is_init_module and any(
        has_std_public_entry(member)
        for member in module.members.values()
        if isinstance(member, Module)
    )


def public_names(module: Module) -> list[str]:
    """Return the names a documented module exposes, in declaration order."""
    if module.exports is not None:
        return [name for name in module.exports if name in module.members]
    if module.is_init_module:
        return [
            name
            for name, member in module.members.items()
            if isinstance(member, Module)
            and not name.startswith("_")
            and (module.package.path != "fly_ruler_std" or has_std_public_entry(member))
        ]
    if module.package.path == "fly_ruler_std":
        return []
    return [
        name
        for name, member in module.members.items()
        if not name.startswith("_") and not isinstance(member, Alias)
    ]


def documented_modules(root: Module, found: dict[str, Module]) -> dict[str, Module]:
    """Return public entries and their namespace pages, keyed by dotted path."""
    if root.path == "fly_ruler_std":
        return {
            path: module
            for path, module in found.items()
            if has_std_public_entry(module)
        }
    return {
        path: module
        for path, module in found.items()
        if not is_private(path)
        and not (module.exports is not None and not module.exports)
    }


def page_path(module: Module) -> Path:
    """Return the page of a documented module relative to its package directory."""
    relative = module.path.partition(".")[2]
    if not relative:
        return Path("index.md")
    path = Path(*relative.split("."))
    if module.is_init_module:
        return path / "index.md"
    return path.with_suffix(".md")


def defining_module(module: Module, name: str) -> str | None:
    """Return the dotted path of the module that defines an exported name."""
    member = module.members[name]
    if isinstance(member, Module):
        return member.path
    target = member.target if isinstance(member, Alias) else member
    if isinstance(target, Module):
        return target.path
    if target is not None and target.module is not None:
        return target.module.path
    return None


def resolved(obj: Object) -> Object | None:
    """Return the object an alias points at, or the object itself."""
    if isinstance(obj, Alias):
        try:
            return obj.target
        except Exception:  # noqa: BLE001 - 未解析的别名按原样保留
            # pragma: no cover - unresolved aliases stay aliases
            return None
    return obj


def slug(text: str) -> str:
    """Return an ASCII anchor id for an object name."""
    cleaned = re.sub(r"[^0-9A-Za-z_-]+", "-", text).strip("-").lower()
    return cleaned or "member"


def kind_label(member: Object) -> str:
    """Return the Chinese label of a member kind."""
    target = resolved(member)
    if target is None:
        return "别名"
    return KIND_LABELS.get(target.kind.value, "成员")


def render_signature(obj: Object) -> str:
    """Return a one-line signature for an object, using the exported name."""
    target = resolved(obj) or obj
    name = obj.name
    if isinstance(target, Attribute):
        annotation = f": {target.annotation}" if target.annotation is not None else ""
        default = "" if target.value is None else clean_field_value(str(target.value))
        value = f" = {default}" if default else ""
        return f"{name}{annotation}{value}"
    if target.kind.value == "type alias":
        value = getattr(target, "value", None)
        return f"type {name} = {value}" if value is not None else f"type {name}"
    prefix = {"function": "def ", "class": "class "}.get(target.kind.value, "")
    try:
        rendered = clean_default(str(target.signature()))
    except Exception:  # noqa: BLE001 - griffe 不能渲染所有对象
        # pragma: no cover - griffe cannot render every object
        rendered = ""
    if rendered.startswith(target.name):
        rendered = name + rendered[len(target.name) :]
    if rendered:
        return prefix + rendered
    if isinstance(target, Class) and target.bases:
        return f"class {name}({', '.join(str(base) for base in target.bases)})"
    return f"{prefix}{name}"


def implementation_pointer(obj: Object) -> str:
    """Return a repo-relative ``path:line`` pointer for an object."""
    target = resolved(obj) or obj
    filepath = getattr(target, "filepath", None)
    if filepath is None:
        return ""
    path = Path(filepath)
    try:
        relative = path.relative_to(REPO_ROOT)
    except ValueError:
        return ""
    lineno = getattr(target, "lineno", None)
    suffix = f":{lineno}" if lineno else ""
    return f"实现位置：`{relative}{suffix}`"


def parameter_defaults(obj: Object) -> dict[str, str | None]:
    """Return the signature defaults of a callable, keyed by parameter name."""
    target = resolved(obj) or obj
    if not isinstance(target, Function):
        return {}
    defaults: dict[str, str | None] = {}
    for parameter in target.parameters:
        defaults[parameter.name] = (
            None if parameter.default is None else clean_default(str(parameter.default))
        )
    return defaults


_CODE_SPAN = re.compile(r"(?P<ticks>`+)(?P<body>.+?)(?P=ticks)")
_LAMBDA_FACTORY = re.compile(r"\(lambda: (?P<body>.+)\)\(\)")

#: pydantic 的 `Field(default_factory=lambda: ...)` 只保留工厂表达式本身。
_FIELD_FACTORY = re.compile(r"Field\(default_factory=lambda: (?P<body>.+)\)$")


def escape_code(match: re.Match[str]) -> str:
    """Return a code span as escaped HTML whose text stays literal."""
    inner = match.group("body")
    for character, entity in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;")):
        inner = inner.replace(character, entity)
    return f"<code>{inner}</code>"


def escape_cell(text: str) -> str:
    """Return a table cell whose pipes cannot break the row.

    Pipes separate table cells, so they must be escaped. Backslash escapes are
    not processed inside Markdown code spans, so spans turn into ``<code>``
    elements first: HTML inline content does honour the escape.
    """
    return _CODE_SPAN.sub(escape_code, text).replace("|", r"\|").replace("\n", " ")


def clean_default(rendered: str) -> str:
    """Return a default value without the ``(lambda: value)()`` or ``Field`` wrapper."""
    cleaned = _LAMBDA_FACTORY.sub(lambda match: match.group("body"), rendered)
    return _FIELD_FACTORY.sub(lambda match: match.group("body"), cleaned)


#: pydantic 字段声明：`Field(...)` 只保留默认值本身，没有默认值时返回空串。
_FIELD_CALL = re.compile(r"^Field\((?P<body>.*)\)$", re.DOTALL)
_FIELD_FACTORY_ARG = re.compile(
    r"default_factory=(?P<factory>.+?)(?:,\s*\w+=|$)", re.DOTALL
)
_FACTORY_LITERALS = {"list": "[]", "dict": "{}", "set": "set()", "tuple": "()"}
_PLAIN_FACTORY = re.compile(r"[A-Za-z_][\w.]*")


def clean_field_value(rendered: str) -> str:
    """Return the default of a pydantic field declaration without ``Field(...)``."""
    match = _FIELD_CALL.match(rendered)
    if match is None:
        return rendered
    body = match.group("body")
    factory = _FIELD_FACTORY_ARG.search(body)
    if factory is not None:
        expression = factory.group("factory").strip()
        if expression.startswith("lambda:"):
            expression = expression[len("lambda:") :].strip()
        if expression in _FACTORY_LITERALS:
            return _FACTORY_LITERALS[expression]
        if _PLAIN_FACTORY.fullmatch(expression):
            return f"{expression}()"
        return expression
    if not body:
        # `Field()` 等价于无默认值。
        return ""
    first = body.split(",", 1)[0].strip()
    # 只有关键字参数时说明该字段是必填的，不渲染默认值。
    return "" if "=" in first else first


def table(header: tuple[str, ...], rows: list[tuple[str, ...]]) -> list[str]:
    """Render a Markdown table."""
    lines = [
        "| " + " | ".join(escape_cell(cell) for cell in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines += [
        "| " + " | ".join(escape_cell(cell) for cell in row) + " |" for row in rows
    ]
    return [*lines, ""]


def render_sections(obj: Object) -> list[str]:
    """Render the parsed Google-style sections of a docstring as Markdown."""
    if obj.docstring is None:
        return []
    lines: list[str] = []
    defaults = parameter_defaults(obj)
    for section in obj.docstring.parsed:
        kind = section.kind.value
        value = section.value
        if kind == "text":
            text = str(value).strip()
            if text:
                lines += [text, ""]
        elif kind in ("parameters", "other_parameters"):
            title = "参数" if kind == "parameters" else "其它参数"
            rows = []
            for item in value:
                fallback = getattr(item, "value", None)
                default = defaults.get(item.name) or fallback or "—"
                rows.append(
                    (
                        f"`{item.name}`",
                        f"`{item.annotation}`" if item.annotation else "—",
                        f"`{clean_default(str(default))}`",
                        item.description.replace("\n", " "),
                    )
                )
            lines += [f"**{title}**", ""]
            lines += table(("名称", "类型", "默认值", "说明"), rows)
        elif kind in ("returns", "yields"):
            title = "返回" if kind == "returns" else "生成"
            rows = [
                (
                    f"`{item.annotation or item.name}`"
                    if (item.annotation or item.name)
                    else "—",
                    item.description.replace("\n", " "),
                )
                for item in value
            ]
            lines += [f"**{title}**", ""]
            lines += table(("类型", "说明"), rows)
        elif kind in ("raises", "warns"):
            title = "异常" if kind == "raises" else "警告"
            rows = [
                (f"`{item.annotation}`", item.description.replace("\n", " "))
                for item in value
            ]
            lines += [f"**{title}**", ""]
            lines += table(("类型", "说明"), rows)
        elif kind == "attributes":
            rows = [
                (
                    f"`{item.name}`",
                    f"`{item.annotation}`" if item.annotation else "—",
                    item.description.replace("\n", " "),
                )
                for item in value
            ]
            lines += ["**属性**", ""]
            lines += table(("名称", "类型", "说明"), rows)
        elif kind == "admonition":
            annotation = (getattr(value, "annotation", None) or "").strip()
            contents = (getattr(value, "contents", None) or "").strip()
            label = {
                "note": "NOTE",
                "tip": "TIP",
                "warning": "WARNING",
                "important": "IMPORTANT",
            }.get(annotation.lower())
            if label:
                lines += [
                    f"> [!{label}]",
                    ">",
                    *[f"> {line}" for line in contents.splitlines()],
                    "",
                ]
            else:
                lines += [
                    f"> **{annotation}**",
                    ">",
                    *[f"> {line}" for line in contents.splitlines()],
                    "",
                ]
        elif kind == "examples":
            for _, content in value:
                text = str(content).strip()
                if text:
                    lines += [text, ""]
        elif kind in ("modules", "classes", "functions", "attributes"):
            rows = [
                (
                    f"`{getattr(item, 'name', '')}`",
                    (getattr(item, "description", "") or "").replace("\n", " "),
                )
                for item in value
            ]
            lines += table(("名称", "说明"), rows)
        else:
            text = str(value).strip()
            if text:
                lines += [text, ""]
    return lines


def render_operator_table(obj: Class) -> list[str]:
    """Render the operator methods of a class as a table."""
    rows: list[tuple[str, ...]] = []
    for name, member in obj.members.items():
        symbol = OPERATOR_SYMBOLS.get(name)
        if symbol is None:
            continue
        target = resolved(member) or member
        docstring = getattr(target, "docstring", None)
        summary = ""
        if docstring is not None:
            parsed = docstring.parsed
            first = str(parsed[0].value).strip() if parsed else docstring.value.strip()
            summary = first.splitlines()[0] if first else ""
        rows.append((f"`{symbol}`", f"`{name}`", summary or "—"))
    if not rows:
        return []
    return ["**运算符**", "", *table(("运算符", "方法", "说明"), rows)]


def render_object(obj: Object, level: int, prefix: str) -> list[str]:
    """Render one object, its operator table and its public members."""
    target = resolved(obj) or obj
    anchor = slug(f"{prefix}.{obj.name}" if prefix else obj.name)
    lines = [
        f'<a id="{anchor}"></a>',
        "",
        f"{'#' * level} `{obj.name}`",
        "",
        "```python",
        render_signature(obj),
        "```",
        "",
    ]
    lines += render_sections(obj)
    if isinstance(target, Class):
        lines += render_operator_table(target)
        for name, member in target.members.items():
            if name.startswith("_") and name != "__init__":
                continue
            if name in OPERATOR_SYMBOLS:
                continue
            if not isinstance(member, (Function, Class, Attribute)):
                continue
            if (
                isinstance(member, Attribute)
                and member.annotation is None
                and member.value is None
            ):
                continue
            lines += render_object(
                member, level + 1, f"{prefix}.{obj.name}" if prefix else obj.name
            )
    pointer = implementation_pointer(obj)
    if pointer:
        lines += [pointer, ""]
    return lines


def render_internal_types(module: Module, contents: str) -> list[str]:
    """Explain std signature aliases without making them public objects."""
    if module.package.path != "fly_ruler_std" or not module.is_init_module:
        return []
    found: dict[str, Module] = {}
    collect_modules(module, found)
    aliases = {
        name: member
        for child in found.values()
        for name, member in child.members.items()
        if not isinstance(member, Alias)
        and member.kind.value == "type alias"
        and name not in public_names(module)
    }
    referenced: dict[str, Object] = {}
    remaining = dict(aliases)
    while remaining:
        selected = {
            name: member
            for name, member in remaining.items()
            if re.search(rf"\b{re.escape(name)}\b", contents)
        }
        if not selected:
            break
        for name, member in selected.items():
            referenced[name] = member
            contents += "\n" + render_signature(member)
            del remaining[name]
    if not referenced:
        return []
    return [
        "## 签名类型说明",
        "",
        "以下别名用于解释参数与返回值，不是本包的公开导出对象。",
        "",
        *table(
            ("内部别名", "类型定义"),
            [
                (f"`{name}`", f"`{render_signature(member)}`")
                for name, member in referenced.items()
            ],
        ),
    ]


def render_page(
    module: Module,
    documented: dict[str, Module],
    pages: dict[str, Path],
) -> str:
    """Render one API reference page."""
    lines = [f"# {module.path}", "", NOTE, ""]
    lines += render_sections(module)
    names = public_names(module)
    if names:
        lines += [
            "## 公开成员",
            "",
            "| 名称 | 类型 | 定义位置 |",
            "| --- | --- | --- |",
        ]
        inline: list[str] = []
        for name in names:
            owner = defining_module(module, name)
            if isinstance(module.members[name], Module):
                link = relative_link(pages[module.path], pages[owner]) if owner else ""
                lines.append(f"| [`{name}`]({link}) | 模块 | [{owner}]({link}) |")
            elif owner is not None and owner != module.path and owner in documented:
                link = relative_link(pages[module.path], pages[owner])
                lines.append(
                    f"| [`{name}`]({link}#{slug(name)}) | {kind_label(module.members[name])} "
                    f"| [{owner}]({link}) |"
                )
            else:
                lines.append(
                    f"| [`{name}`](#{slug(name)}) | {kind_label(module.members[name])} | 本页 |"
                )
                inline.append(name)
        lines.append("")
        if inline:
            lines += ["## 定义", ""]
            for name in inline:
                lines += render_object(module.members[name], 3, "")
    contents = "\n".join(lines)
    lines += render_internal_types(module, contents)
    return "\n".join(lines).rstrip() + "\n"


def relative_link(source: Path, target: Path) -> str:
    """Return a Markdown link target from one generated page to another."""
    return os.path.relpath(target, start=source.parent)


def main() -> None:
    """Generate every API reference page."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DOCS_ROOT / "api")
    arguments = parser.parse_args()
    out_root = arguments.output
    roots = load_package_roots()
    for package, directory, _ in PACKAGES:
        root = roots[package]
        found: dict[str, Module] = {}
        collect_modules(root, found)
        documented = documented_modules(root, found)
        pages = {path: page_path(module) for path, module in documented.items()}
        target_dir = out_root / directory
        if target_dir.exists():
            shutil.rmtree(target_dir)
        for path in sorted(documented):
            module = documented[path]
            destination = target_dir / pages[path]
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(
                render_page(module, documented, pages), encoding="utf-8"
            )
        print(
            f"{package}: {len(documented)} pages -> "
            f"{target_dir.relative_to(out_root.parent)}"
        )


if __name__ == "__main__":
    main()

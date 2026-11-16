"""把 FlyRuler 的 API 参考页面渲染到 `docs/api`。

每个公开模块一页：模块 docstring、公开成员索引，以及本页定义的对象。
对象按 Google 风格 section 渲染成签名、参数表、返回、异常、示例与实现位置；
类的运算符（`+`、`@`、`>>`…）汇总成一张运算符表。

Graph/Plot 的公开 Python 接口与其他 std 工具使用同一生成流程。
由 `fr-docs-dev gen-api` 调用，生成结果经 prettier 格式化后提交。
"""

from __future__ import annotations

import ast
import os
import re
import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from griffe import (
    Alias,
    Attribute,
    Class,
    DocstringSectionAdmonition,
    DocstringSectionAttributes,
    DocstringSectionClasses,
    DocstringSectionExamples,
    DocstringSectionFunctions,
    DocstringSectionModules,
    DocstringSectionOtherParameters,
    DocstringSectionParameters,
    DocstringSectionRaises,
    DocstringSectionReturns,
    DocstringSectionText,
    DocstringSectionWarns,
    DocstringSectionYields,
    ExprCall,
    Function,
    Module,
    Object,
    Parameters,
    TypeAlias,
)

from ..paths import REPO_ROOT
from .packages import load_package_roots, selected_packages
from .public_surface import (
    Member,
    collect_modules,
    defining_module,
    documented_modules,
    page_path,
    public_names,
    resolved,
)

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
    "> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，"
    "请勿手工编辑；重新生成执行 `just api`。"
)

# These objects are created by operations. Their constructors accept assembly
# details that are not supported user factories.
RESULT_OBJECTS: Final[frozenset[str]] = frozenset(
    {
        "fly_ruler_docs.server.DocsServer",
        "fly_ruler_core.artifacts.types.Artifact",
        "fly_ruler_core.artifacts.project.SourceProject",
        "fly_ruler_core.artifacts.project.ProjectDescription",
        "fly_ruler_core.model.declaration.ModelDeclaration",
        "fly_ruler_core.model.program.ModelProgram",
        "fly_ruler_core.model.resources._prepared.PreparedResources",
        "fly_ruler_core.artifacts.target.TargetProgram",
        "fly_ruler_core.artifacts.reader.ArtifactReader",
        "fly_ruler_core.operation.CompilationEvent",
        "fly_ruler_core.operation.CompilationReport",
        "fly_ruler_core.runtime.bound.BoundProgram",
        "fly_ruler_core.runtime.batch.BatchModel",
        "fly_ruler_core.runtime.batch.BatchVariableView",
        "fly_ruler_core.runtime.instance.CasadiFunctionView",
        "fly_ruler_core.runtime.instance.CasadiModel",
        "fly_ruler_core.runtime.instance.RuntimeInstance",
        "fly_ruler_core.model.layout.ModelLayout",
        "fly_ruler_core.model.analysis.ModelAnalysis",
        "fly_ruler_core.model.analysis.ExpressionRoot",
        "fly_ruler_core.model.initialization.ModelInitialization",
        "fly_ruler_core.artifacts.optimization.OptimizationReport",
        "fly_ruler_core.artifacts.optimization.EntryOptimization",
        "fly_ruler_core.artifacts.generation.BlockRepresentation",
        "fly_ruler_core.runtime.instance.NativeModel",
        "fly_ruler_core.model.layout.StatePairInfo",
        "fly_ruler_core.artifacts.target.TargetDescription",
        "fly_ruler_core.artifacts.target.EntryContract",
        "fly_ruler_core.artifacts.target.ArgumentContract",
        "fly_ruler_core.model.layout.VariableSpaceLayout",
        "fly_ruler_core.model.layout.VariableInfo",
        "fly_ruler_core.runtime.variable.VariableView",
    }
)

BUILTIN_TARGETS: Final[frozenset[str]] = frozenset({"numpy", "jax", "casadi"})
_BUILTIN_TARGET_PARAMETER = re.compile(
    r"target: _BuiltinTarget\[Literal\[['\"](?P<name>numpy|jax|casadi)['\"]\]\]"
    r"(?: \| None)?(?: = (?P<default>numpy|jax|casadi|None))?"
)
_BUILTIN_TARGET_TYPE = re.compile(
    r"_BuiltinTarget\[Literal\[['\"](?P<name>numpy|jax|casadi)['\"]\]\]"
)


def slug(text: str) -> str:
    """Return an ASCII anchor id for an object name."""
    cleaned = re.sub(r"[^0-9A-Za-z_-]+", "-", text).strip("-").lower()
    return cleaned or "member"


def kind_label(member: Member) -> str:
    """Return the Chinese label of a member kind."""
    target = resolved(member)
    if target is None:
        return "别名"
    return KIND_LABELS.get(target.kind.value, "成员")


def render_signature(obj: Member) -> str:
    """Return a one-line signature for an object, using the exported name."""
    target = resolved(obj) or obj
    name = obj.name
    if isinstance(target, Attribute):
        if target.path == f"fly_ruler_core.targets.{name}" and name in BUILTIN_TARGETS:
            return f"targets.{name}"
        annotation = f": {target.annotation}" if target.annotation is not None else ""
        default = "" if target.value is None else clean_field_value(str(target.value))
        value = f" = {default}" if default else ""
        return f"{name}{annotation}{value}"
    if target.kind.value == "type alias":
        alias_value = target.value if isinstance(target, (TypeAlias, Alias)) else None
        if alias_value is None:
            return f"type {name}"
        return f"type {name} = {alias_value}"
    prefix = {"function": "def ", "class": "class "}.get(target.kind.value, "")
    rendered = ""
    if isinstance(target, (Function, Class, Alias)):
        signature_target = target
        initializer = None
        if isinstance(target, Class) and "dataclass" in target.labels:
            initializer = target.members.get("__init__")
        elif (
            isinstance(target, Function)
            and target.name == "__init__"
            and isinstance(target.parent, Class)
            and "dataclass" in target.parent.labels
        ):
            initializer = target
        if isinstance(initializer, Function) and any(
            parameter.name.startswith("_") for parameter in initializer.parameters
        ):
            # Render a separate view; keep Griffe's source model intact for other pages.
            signature_target = Function(
                target.name,
                parameters=Parameters(
                    *(
                        parameter
                        for parameter in initializer.parameters
                        if not parameter.name.startswith("_")
                    )
                ),
                returns=initializer.returns if isinstance(target, Function) else None,
                parent=initializer.parent,
            )
        try:
            rendered = clean_default(str(signature_target.signature()))
        except Exception:  # noqa: BLE001 - griffe 不能渲染所有对象
            # pragma: no cover - griffe cannot render every object
            rendered = ""
    if rendered.startswith(target.name):
        rendered = name + rendered[len(target.name) :]
    if isinstance(target, Class) and target.path in RESULT_OBJECTS:
        return f"class {name}"
    if rendered:
        return prefix + rendered
    if isinstance(target, Class) and target.bases:
        return f"class {name}({', '.join(str(base) for base in target.bases)})"
    return f"{prefix}{name}"


def render_annotation(annotation: object) -> str:
    """Render private built-in target classes as their public singleton paths."""
    return _BUILTIN_TARGET_TYPE.sub(
        lambda match: f"targets.{match.group('name')}", str(annotation)
    )


def overload_functions(obj: Member) -> list[Function]:
    """Return the parsed overload declarations for a callable."""
    if isinstance(obj, Alias):
        target = resolved(obj)
        if not isinstance(target, Function):
            return []
        overloads = obj.overloads
    elif isinstance(obj, Function):
        overloads = obj.overloads
    else:
        return []
    if not isinstance(overloads, list):
        return []
    return [overload for overload in overloads if isinstance(overload, Function)]


def overload_parameter_contract(obj: Member) -> dict[str, tuple[str, str]]:
    """Return parameter type/default summaries derived from public overloads."""
    contracts: dict[str, tuple[str, str]] = {}
    overloads = overload_functions(obj)
    parameter_names = dict.fromkeys(
        parameter.name for overload in overloads for parameter in overload.parameters
    )
    for name in parameter_names:
        parameters = [
            parameter
            for overload in overloads
            for parameter in overload.parameters
            if parameter.name == name
        ]
        annotations = list(
            dict.fromkeys(
                render_annotation(parameter.annotation)
                for parameter in parameters
                if parameter.annotation is not None
            )
        )
        defaults = list(
            dict.fromkeys(
                None
                if parameter.default is None
                else clean_default(str(parameter.default))
                for parameter in parameters
            )
        )
        annotation = " | ".join(annotations) or "—"
        default = defaults[0] if len(defaults) == 1 else "见上方重载表"
        contracts[name] = (annotation, default or "—")
    return contracts


def overload_return_type(obj: Member) -> str | None:
    """Return the union of overload return types, when overloads are available."""
    returns = list(
        dict.fromkeys(
            render_annotation(overload.returns)
            for overload in overload_functions(obj)
            if overload.returns is not None
        )
    )
    return " | ".join(returns) or None


def render_overload_table(obj: Member) -> list[str]:
    """Render a callable's overloads with public target values and results."""
    overloads = overload_functions(obj)
    if not overloads:
        return []

    rows: list[tuple[str, str]] = []
    for overload in overloads:
        if not isinstance(overload, Function):
            continue
        signature = clean_default(str(overload.signature()))
        target_match = _BUILTIN_TARGET_PARAMETER.search(signature)
        if target_match is not None:
            target_name = target_match.group("name")
            signature = _BUILTIN_TARGET_PARAMETER.sub(
                f"target=targets.{target_name}", signature
            )
        signature, separator, returns = signature.partition(" -> ")
        if not separator:
            returns = "—"
        rows.append((f"`{signature}`", f"`{returns}`"))

    return ["**重载**", "", *table(("调用形式", "返回类型"), rows)]


def is_result_object(obj: Member) -> bool:
    """Return whether a public class is constructed by a library operation."""
    target = resolved(obj)
    return isinstance(target, Class) and target.path in RESULT_OBJECTS


def is_builtin_target(obj: Member) -> bool:
    """Return whether an attribute is one of the public built-in targets."""
    target = resolved(obj)
    return (
        isinstance(target, Attribute)
        and target.path == f"fly_ruler_core.targets.{obj.name}"
        and obj.name in BUILTIN_TARGETS
    )


def implementation_pointer(obj: Member) -> str:
    """Return a repo-relative ``path:line`` pointer for an object."""
    target = resolved(obj) or obj
    filepath = target.filepath
    if not isinstance(filepath, Path):
        return ""
    try:
        relative = filepath.relative_to(REPO_ROOT)
    except ValueError:
        return ""
    lineno = target.lineno
    suffix = f":{lineno}" if lineno else ""
    return f"实现位置：`{relative}{suffix}`"


def parameter_defaults(obj: Member) -> dict[str, str | None]:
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
    # Prettier rewrites __dunder__ as **dunder** inside raw HTML code tags.
    # Entities preserve the literal method name through formatting and rendering.
    inner = inner.replace("__", "&#95;&#95;")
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
    call = ast.parse(rendered, mode="eval").body
    assert isinstance(call, ast.Call)
    default = next(
        (keyword.value for keyword in call.keywords if keyword.arg == "default"),
        call.args[0] if call.args else None,
    )
    if default is None or (
        isinstance(default, ast.Constant) and default.value is Ellipsis
    ):
        return ""
    # AST boundaries preserve commas inside lists, tuples and nested expressions.
    source = ast.get_source_segment(rendered, default)
    assert source is not None
    return source


def table(header: tuple[str, ...], rows: Sequence[tuple[str, ...]]) -> list[str]:
    """Render a Markdown table."""
    lines = [
        "| " + " | ".join(escape_cell(cell) for cell in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines += [
        "| " + " | ".join(escape_cell(cell) for cell in row) + " |" for row in rows
    ]
    return [*lines, ""]


def render_sections(obj: Member) -> list[str]:
    """Render the parsed Google-style sections of a docstring as Markdown."""
    if obj.docstring is None:
        return []
    lines: list[str] = []
    defaults = parameter_defaults(obj)
    overload_parameters = overload_parameter_contract(obj)
    overload_returns = overload_return_type(obj)
    for section in obj.docstring.parsed:
        if isinstance(section, DocstringSectionText):
            text = str(section.value).strip()
            if text:
                lines += [text, ""]
        elif isinstance(section, DocstringSectionParameters):
            title = (
                "其它参数"
                if isinstance(section, DocstringSectionOtherParameters)
                else "参数"
            )
            parameter_rows: list[tuple[str, ...]] = []
            for item in section.value:
                overload_parameter = overload_parameters.get(item.name)
                annotation = (
                    overload_parameter[0]
                    if overload_parameter is not None
                    else render_annotation(item.annotation)
                    if item.annotation
                    else "—"
                )
                default = (
                    overload_parameter[1]
                    if overload_parameter is not None
                    else defaults.get(item.name) or item.value or "—"
                )
                parameter_rows.append(
                    (
                        f"`{item.name}`",
                        f"`{annotation}`" if annotation != "—" else "—",
                        f"`{clean_default(str(default))}`",
                        item.description.replace("\n", " "),
                    )
                )
            lines += [f"**{title}**", ""]
            lines += table(("名称", "类型", "默认值", "说明"), parameter_rows)
        elif isinstance(section, (DocstringSectionReturns, DocstringSectionYields)):
            title = "返回" if isinstance(section, DocstringSectionReturns) else "生成"
            if overload_returns:
                description = " ".join(
                    item.description.replace("\n", " ") for item in section.value
                )
                return_rows = [(f"`{overload_returns}`", description)]
            else:
                return_rows = [
                    (
                        f"`{render_annotation(item.annotation) or item.name}`"
                        if (item.annotation or item.name)
                        else "—",
                        item.description.replace("\n", " "),
                    )
                    for item in section.value
                ]
            lines += [f"**{title}**", ""]
            lines += table(("类型", "说明"), return_rows)
        elif isinstance(section, (DocstringSectionRaises, DocstringSectionWarns)):
            title = "异常" if isinstance(section, DocstringSectionRaises) else "警告"
            raise_rows = [
                (f"`{item.annotation}`", item.description.replace("\n", " "))
                for item in section.value
            ]
            lines += [f"**{title}**", ""]
            lines += table(("类型", "说明"), raise_rows)
        elif isinstance(section, DocstringSectionAttributes):
            attribute_rows = [
                (
                    f"`{item.name}`",
                    f"`{item.annotation}`" if item.annotation else "—",
                    item.description.replace("\n", " "),
                )
                for item in section.value
            ]
            lines += ["**属性**", ""]
            lines += table(("名称", "类型", "说明"), attribute_rows)
        elif isinstance(section, DocstringSectionAdmonition):
            raw_annotation = section.value.annotation
            annotation = (
                raw_annotation.strip() if isinstance(raw_annotation, str) else ""
            )
            contents = section.value.contents.strip()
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
        elif isinstance(section, DocstringSectionExamples):
            for _, content in section.value:
                text = str(content).strip()
                if text:
                    lines += [text, ""]
        elif isinstance(
            section,
            (
                DocstringSectionModules,
                DocstringSectionClasses,
                DocstringSectionFunctions,
            ),
        ):
            member_rows = [
                (f"`{item.name}`", item.description.replace("\n", " "))
                for item in section.value
            ]
            lines += table(("名称", "说明"), member_rows)
        else:
            text = str(section.value).strip()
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
        docstring = target.docstring
        summary = ""
        if docstring is not None:
            parsed = docstring.parsed
            first = str(parsed[0].value).strip() if parsed else docstring.value.strip()
            summary = first.splitlines()[0] if first else ""
        rows.append((f"`{symbol}`", f"`{name}`", summary or "—"))
    if not rows:
        return []
    return ["**运算符**", "", *table(("运算符", "方法", "说明"), rows)]


def render_object(obj: Member, level: int, prefix: str) -> list[str]:
    """Render one object, its operator table and its public members."""
    target = resolved(obj) or obj
    anchor = slug(f"{prefix}.{obj.name}" if prefix else obj.name)
    lines = [
        f'<a id="{anchor}"></a>',
        "",
        f"{'#' * level} `{obj.name}`",
        "",
    ]
    overload_table = render_overload_table(obj)
    if overload_table:
        lines += overload_table
    else:
        lines += ["```python", render_signature(obj), "```", ""]
    lines += render_sections(obj)
    class_target = target if isinstance(target, Class) else None
    if (
        not is_builtin_target(obj)
        and isinstance(target, Attribute)
        and isinstance(target.value, ExprCall)
    ):
        constructor = target.module.members.get(str(target.value.function))
        if isinstance(constructor, Class) and constructor.name.startswith("_"):
            class_target = constructor
    if class_target is not None:
        lines += render_operator_table(class_target)
        for name, member in class_target.members.items():
            if isinstance(target, Attribute) and name == "__init__":
                continue
            if name == "__init__" and is_result_object(obj):
                continue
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
    """按别名名称稳定展示 std 签名类型，不新增公开导出。"""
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
                for name, member in sorted(referenced.items())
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
            owner = defining_module(module, name, documented)
            member = module.members[name]
            if isinstance(member, Module):
                link = relative_link(pages[module.path], pages[owner]) if owner else ""
                lines.append(f"| [`{name}`]({link}) | 模块 | [{owner}]({link}) |")
            elif owner is not None and owner != module.path and owner in documented:
                link = relative_link(pages[module.path], pages[owner])
                label = kind_label(member)
                lines.append(
                    f"| [`{name}`]({link}#{slug(name)}) | {label} | [{owner}]({link}) |"
                )
            else:
                label = kind_label(member)
                lines.append(f"| [`{name}`](#{slug(name)}) | {label} | 本页 |")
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


def generate_all(out_root: Path, *, packages: Sequence[str] | None = None) -> None:
    """Generate every API reference page under an output directory.

    Args:
        out_root: 输出根目录，每个包写到它的子目录（如 `out_root/core`）；
            已存在的包目录会先整目录删除，保证结果与源码一一对应。
        packages: Python 导入名的子集；省略时生成全部 Python 参考。
    """
    python_packages = packages
    selected = selected_packages(python_packages)
    roots = load_package_roots(python_packages)
    for package, directory, _ in selected:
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

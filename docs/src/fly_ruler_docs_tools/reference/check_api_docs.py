"""校验 API 参考背后的 docstring 是否完整、可渲染。

检查对象是 API 参考会渲染的每一个公开对象（含类的公开成员与运算符），规则如下：

- 有摘要（`type X = ...` 类型别名除外，它无法携带 docstring）。
- 正文是 Markdown，没有 RST 残留。
- 公开函数与方法：有参数就要有 `Args:`，`Args:` 名称与签名一致；
  有非 `None` 返回标注就要有 `Returns:`；函数体里有 `raise` 就要有 `Raises:`。
- `Examples:` 里的代码块必须带语言标注并能被 `ast.parse` 解析。

由 `fr-docs-dev check-api` 调用；`--report` 只打印缺口清单，始终返回 0。
"""

from __future__ import annotations

import sys

from griffe import (
    Alias,
    Attribute,
    Class,
    DocstringSection,
    DocstringSectionAttributes,
    DocstringSectionExamples,
    DocstringSectionParameters,
    Function,
    Module,
)

from ..policy.style_rules import parses_as_python, style_issues
from .doc_models import attribute_names, example_blocks, parameter_names, sections_of
from .packages import PACKAGES, load_package_roots
from .public_surface import (
    Member,
    collect_modules,
    documented_modules,
    public_names,
    resolved,
)

# pydantic 的 model_post_init 会收到内部上下文参数，它不是使用者要传的实参。
SKIPPED_PARAMETERS = frozenset({"self", "cls", "__context"})


def raises_in_source(target: Function) -> bool:
    """Return whether a callable body raises an exception."""
    source = target.source
    if not source:
        return False
    return any(
        line.lstrip().startswith("raise ") or line.strip() == "raise"
        for line in source.splitlines()
    )


def check_callable(target: Function) -> list[str]:
    """Return the docstring problems of a function, method or operator."""
    issues: list[str] = []
    if target.docstring is None:
        return ["缺少摘要"]
    issues += list(style_issues(target.docstring.value))
    sections = sections_of(target.docstring)
    parameters = [
        parameter.name
        for parameter in target.parameters
        if parameter.name not in SKIPPED_PARAMETERS
    ]
    if parameters:
        parameters_section = sections.get("parameters")
        if not isinstance(parameters_section, DocstringSectionParameters):
            issues.append("缺少 Args:")
        else:
            documented = parameter_names(parameters_section)
            missing = [
                parameter for parameter in parameters if parameter not in documented
            ]
            extra = [
                parameter for parameter in documented if parameter not in parameters
            ]
            if missing:
                issues.append(f"Args: 缺少参数 {', '.join(missing)}")
            if extra:
                issues.append(f"Args: 多出参数 {', '.join(extra)}")
    returns = target.returns
    if (
        returns
        and str(returns) not in {"None", "NoneType"}
        and "returns" not in sections
    ):
        issues.append("缺少 Returns:")
    if "raises" not in sections and raises_in_source(target):
        issues.append("缺少 Raises:")
    examples_section = sections.get("examples")
    if isinstance(examples_section, DocstringSectionExamples):
        blocks, problems = example_blocks(examples_section)
        issues += problems
        for block in blocks:
            error = parses_as_python(block)
            if error:
                issues.append(error)
    return issues


def check_class(target: Class) -> list[str]:
    """Return the docstring problems of a class and its public members."""
    issues: list[str] = []
    sections: dict[str, DocstringSection] = {}
    if target.docstring is None:
        issues.append("缺少摘要")
    else:
        issues += list(style_issues(target.docstring.value))
        sections = sections_of(target.docstring)
        init = target.members.get("__init__")
        # griffe 会为 @dataclass 合成一个没有源码位置的 __init__。这类构造函数
        # 的参数就是类体里的字段，已经逐个按成员检查过，因此不再要求类
        # docstring 重复一份 Args:；手写的 __init__ 仍然必须说明参数。
        synthetic_init = init is not None and not init.lineno
        parameters = (
            [
                parameter.name
                for parameter in init.parameters
                if parameter.name not in SKIPPED_PARAMETERS
            ]
            if isinstance(init, (Function, Alias)) and not synthetic_init
            else []
        )
        parameters_section = sections.get("parameters")
        if parameters and not isinstance(
            parameters_section, DocstringSectionParameters
        ):
            init_docstring = init.docstring if init is not None else None
            init_parameters = sections_of(init_docstring).get("parameters")
            if not isinstance(init_parameters, DocstringSectionParameters):
                issues.append("缺少 Args:（构造参数未说明）")
    # 类 docstring 的 Attributes: 是字段说明的正式写法；griffe 只会把该
    # 段落挂到 @dataclass 合成的成员上，pydantic 模型的字段拿不到，因此这
    # 里显式把它当作成员摘要的来源。
    attributes_section = sections.get("attributes")
    documented = (
        set(attribute_names(attributes_section))
        if isinstance(attributes_section, DocstringSectionAttributes)
        else set()
    )
    for member_name, member in target.members.items():
        if member_name.startswith("_") and member_name != "__init__":
            continue
        if not member.lineno:
            # griffe 为 @dataclass 等语法糖合成的成员没有源码位置，
            # 也无法在源码里写 docstring，因此不纳入检查。
            continue
        member_issues = check_member(member)
        if member_name in documented:
            member_issues = [issue for issue in member_issues if issue != "缺少摘要"]
        issues += [f"{member_name} {issue}" for issue in member_issues]
    return issues


def check_member(member: Member) -> list[str]:
    """Return the docstring problems of one member."""
    target = resolved(member)
    if target is None:
        return ["别名无法解析"]
    if isinstance(target, Function):
        return check_callable(target)
    if isinstance(target, Class):
        return [f"{member.name} {issue}" for issue in check_class(target)]
    if isinstance(target, Attribute):
        if target.annotation is None and target.value is None:
            return []
        if target.docstring is None:
            return ["缺少摘要"]
        return list(style_issues(target.docstring.value))
    return []


def check_module(package: str, module: Module) -> dict[str, list[str]]:
    """Return the problems of every object a module page renders."""
    found: dict[str, list[str]] = {}
    # 模块 docstring 的 Attributes: 同样可以说明模块级常量，规则与类一致。
    sections = sections_of(module.docstring)
    attributes_section = sections.get("attributes")
    documented = (
        set(attribute_names(attributes_section))
        if isinstance(attributes_section, DocstringSectionAttributes)
        else set()
    )
    for name in public_names(module):
        member = module.members[name]
        if isinstance(member, Module):
            continue
        target = resolved(member)
        if target is None:
            found[f"{package}|{module.path}|{name}"] = ["别名无法解析"]
            continue
        if isinstance(target, Function):
            issues = check_callable(target)
        elif isinstance(target, Class):
            issues = check_class(target)
        elif isinstance(target, Attribute):
            issues = check_member(target)
            if name in documented:
                issues = [issue for issue in issues if issue != "缺少摘要"]
        else:
            issues = []
        if issues:
            found[f"{package}|{module.path}|{name}"] = issues
    return found


def collect() -> dict[str, list[str]]:
    """Return every problem keyed by `包|模块路径|对象名`."""
    problems: dict[str, list[str]] = {}
    roots = load_package_roots()
    for package, _, _source in PACKAGES:
        root = roots[package]
        found: dict[str, Module] = {}
        collect_modules(root, found)
        for module in documented_modules(root, found).values():
            problems.update(check_module(package, module))
    return problems


def run(*, report: bool) -> int:
    """Run the gate and report the result.

    Args:
        report: 只打印缺口清单并返回 0，不把缺口当成失败。

    Returns:
        0 表示通过（或报告模式），1 表示发现缺口。
    """
    problems = collect()
    if report:
        for key in sorted(problems):
            print(key)
            for issue in problems[key]:
                print(f"    {issue}")
        print(f"缺口对象 {len(problems)} 个")
        return 0
    for key in sorted(problems):
        print(key, file=sys.stderr)
        for issue in problems[key]:
            print(f"    {issue}", file=sys.stderr)
    if problems:
        print(
            f"API docstring 门禁失败：缺口 {len(problems)} 个对象。补齐注释后重跑。",
            file=sys.stderr,
        )
        return 1
    print("API docstring 门禁通过：缺口 0 个")
    return 0

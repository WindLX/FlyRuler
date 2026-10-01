#!/usr/bin/env python3
"""校验 API 参考背后的 docstring 是否完整、可渲染。

检查对象是 API 参考会渲染的每一个公开对象（含类的公开成员与运算符），规则如下：

- 有摘要（`type X = ...` 类型别名除外，它无法携带 docstring）。
- 正文是 Markdown，没有 RST 残留。
- 公开函数与方法：有参数就要有 `Args:`，`Args:` 名称与签名一致；
  有非 `None` 返回标注就要有 `Returns:`；函数体里有 `raise` 就要有 `Raises:`。
- `Examples:` 里的代码块必须带语言标注并能被 `ast.parse` 解析。

已经存在但尚未重写的缺口记录在基线文件里（默认 `scripts/api_docs_baseline.txt`），
只报“基线之外”的新问题，随各子事项重写逐步删条目，最终基线清空。

用法：

    .venv/bin/python docs/scripts/check_api_docs.py             # 门禁模式
    .venv/bin/python docs/scripts/check_api_docs.py --report    # 只报告，不失败
    .venv/bin/python docs/scripts/check_api_docs.py --update-baseline
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _docstring_rules as rules
import gen_api_reference as gen
from griffe import Attribute, Class, Function, Module, Object

BASELINE = Path(__file__).resolve().parent / "api_docs_baseline.txt"
BASELINE_HEADER = (
    "已知缺口基线：每个对象一行 `包|模块路径|对象名`，`包|模块路径` 覆盖该模块全部对象。"
    "随各子事项重写删条目，最终清空。"
)
# pydantic 的 model_post_init 会收到内部上下文参数，它不是使用者要传的实参。
SKIPPED_PARAMETERS = frozenset({"self", "cls", "__context"})


def raises_in_source(target: Object) -> bool:
    """Return whether a callable body raises an exception."""
    source = getattr(target, "source", None)
    if not source:
        return False
    return any(
        line.lstrip().startswith("raise ") or line.strip() == "raise"
        for line in str(source).splitlines()
    )


def check_callable(target: Object) -> list[str]:
    """Return the docstring problems of a function, method or operator."""
    issues: list[str] = []
    if target.docstring is None:
        return ["缺少摘要"]
    issues += list(rules.style_issues(target.docstring.value))
    sections = rules.sections_of(target.docstring)
    parameters = [
        parameter.name
        for parameter in getattr(target, "parameters", [])
        if parameter.name not in SKIPPED_PARAMETERS
    ]
    if parameters:
        if "parameters" not in sections:
            issues.append("缺少 Args:")
        else:
            documented = rules.parameter_names(sections["parameters"])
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
    returns = getattr(target, "returns", None)
    if (
        returns
        and str(returns) not in {"None", "NoneType"}
        and "returns" not in sections
    ):
        issues.append("缺少 Returns:")
    if "raises" not in sections and raises_in_source(target):
        issues.append("缺少 Raises:")
    if "examples" in sections:
        blocks, problems = rules.example_blocks(sections["examples"])
        issues += problems
        for block in blocks:
            error = rules.parses_as_python(block)
            if error:
                issues.append(error)
    return issues


def check_class(target: Class) -> list[str]:
    """Return the docstring problems of a class and its public members."""
    issues: list[str] = []
    if target.docstring is None:
        issues.append("缺少摘要")
    else:
        issues += list(rules.style_issues(target.docstring.value))
        sections = rules.sections_of(target.docstring)
        init = target.members.get("__init__")
        # griffe 会为 @dataclass 合成一个没有源码位置的 __init__。这类构造函数
        # 的参数就是类体里的字段，已经逐个按成员检查过，因此不再要求类
        # docstring 重复一份 Args:；手写的 __init__ 仍然必须说明参数。
        synthetic_init = init is not None and not getattr(init, "lineno", 0)
        parameters = (
            [
                parameter.name
                for parameter in getattr(init, "parameters", [])
                if parameter.name not in SKIPPED_PARAMETERS
            ]
            if init is not None and not synthetic_init
            else []
        )
        if parameters and "parameters" not in sections:
            init_docstring = getattr(init, "docstring", None)
            if init_docstring is None or "parameters" not in rules.sections_of(
                init_docstring
            ):
                issues.append("缺少 Args:（构造参数未说明）")
    # 类 docstring 的 Attributes: 是字段说明的正式写法；griffe 只会把该
    # 段落挂到 @dataclass 合成的成员上，pydantic 模型的字段拿不到，因此这
    # 里显式把它当作成员摘要的来源。
    documented = set(rules.attribute_names(sections.get("attributes", [])))
    for member_name, member in target.members.items():
        if member_name.startswith("_") and member_name != "__init__":
            continue
        if not getattr(member, "lineno", 0):
            # griffe 为 @dataclass 等语法糖合成的成员没有源码位置，
            # 也无法在源码里写 docstring，因此不纳入检查。
            continue
        member_issues = check_member(member)
        if member_name in documented:
            member_issues = [issue for issue in member_issues if issue != "缺少摘要"]
        issues += [f"{member_name} {issue}" for issue in member_issues]
    return issues


def check_member(member: Object) -> list[str]:
    """Return the docstring problems of one member."""
    target = gen.resolved(member)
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
        return list(rules.style_issues(target.docstring.value))
    return []


def check_module(package: str, module: Module) -> dict[str, list[str]]:
    """Return the problems of every object a module page renders."""
    found: dict[str, list[str]] = {}
    # 模块 docstring 的 Attributes: 同样可以说明模块级常量，规则与类一致。
    sections = rules.sections_of(module.docstring)
    documented = set(rules.attribute_names(sections.get("attributes", [])))
    for name in gen.public_names(module):
        member = module.members[name]
        if isinstance(member, Module):
            continue
        target = gen.resolved(member)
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
    roots = gen.load_package_roots()
    for package, _, _source in gen.PACKAGES:
        root = roots[package]
        found: dict[str, Module] = {}
        gen.collect_modules(root, found)
        for module in gen.documented_modules(root, found).values():
            problems.update(check_module(package, module))
    return problems


def main() -> int:
    """Run the gate and report the result."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--report", action="store_true", help="只打印缺口清单，始终返回 0"
    )
    parser.add_argument(
        "--update-baseline", action="store_true", help="把当前缺口写入基线文件"
    )
    parser.add_argument("--baseline", type=Path, default=BASELINE, help="基线文件路径")
    arguments = parser.parse_args()

    problems = collect()
    if arguments.update_baseline:
        rules.write_baseline(arguments.baseline, problems.keys(), BASELINE_HEADER)
        print(f"已写入基线：{arguments.baseline}（{len(problems)} 个对象）")
        return 0

    baseline = rules.load_baseline(arguments.baseline)
    known = {
        key: value for key, value in problems.items() if rules.covered(baseline, key)
    }
    new = {
        key: value
        for key, value in problems.items()
        if not rules.covered(baseline, key)
    }
    if arguments.report:
        for key in sorted(problems):
            print(key)
            for issue in problems[key]:
                print(f"    {issue}")
        print(f"缺口对象 {len(problems)} 个（已知 {len(known)}，新增 {len(new)}）")
        return 0
    for key in sorted(new):
        print(key, file=sys.stderr)
        for issue in new[key]:
            print(f"    {issue}", file=sys.stderr)
    if new:
        print(
            f"API docstring 门禁失败：新增缺口 {len(new)} 个对象（已知 {len(known)} 个）。"
            "补齐注释，或确认后执行 --update-baseline。",
            file=sys.stderr,
        )
        return 1
    print(f"API docstring 门禁通过：新增缺口 0 个（已知待重写 {len(known)} 个对象）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

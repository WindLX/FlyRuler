"""从一次共享 CasADi 发射建立 C 符号/依赖计划，再发射独立编译单元。

CasADi 的 Python CodeGenerator 不提供跨生成器依赖绑定。重复 add 到不同
CodeGenerator 会复制资源，JIT/External 则增加宿主编译器与临时动态库依赖。
这里保留一次全图发射的去重结果，以 C AST 建立定义、声明、调用与数据引用，
再显式赋予每个符号唯一归属。不是按行数或正则截断函数体。
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import casadi as ca
import tree_sitter_c
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from tree_sitter import Language, Node, Parser, Query, QueryCursor

from fly_ruler_core._filesystem import _copy_file, _filesystem_path


@dataclass(frozen=True)
class _Definition:
    """解析后的一个 C 函数或数据定义，携带原始字节、声明、符号依赖与内联选择。"""

    name: str
    kind: Literal["function", "data"]
    declaration: bytes
    definition: bytes
    dependencies: tuple[str, ...]
    logical_name: str
    inline: bool


_INLINE_HELPER_BYTES = 2 * 1024
_LARGE_ARRAY_BYTES = 64 * 1024

_UNIT_TEMPLATES = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates" / "c_units"),
    undefined=StrictUndefined,
    keep_trailing_newline=True,
)


@dataclass(frozen=True)
class _CSourceFile:
    """符号归属完成后的单个物理源文件。"""

    source: str
    definitions: tuple[_Definition, ...]
    dependencies: tuple[str, ...]

    @property
    def functions(self) -> tuple[str, ...]:
        """按定义顺序返回本源文件的逻辑函数名，不把静态数据符号混入入口列表。"""
        return tuple(
            d.logical_name or d.name for d in self.definitions if d.kind == "function"
        )

    def metadata(self) -> dict[str, object]:
        """投影源文件、符号、公开函数和依赖信息，供独立构建及恢复共用。"""
        return {
            "source": self.source,
            "symbols": [d.name for d in self.definitions],
            "functions": list(self.functions),
            "dependencies": list(self.dependencies),
            "definitions": [
                {"symbol": d.name, "kind": d.kind, "references": list(d.dependencies)}
                for d in self.definitions
            ],
        }


@dataclass(frozen=True)
class _CompilationUnitPlan:
    """已发射的物理文件清单，不承载构建工具链或 IPO 策略。"""

    sources: tuple[str, ...]
    archive: Path
    units: tuple[_CSourceFile, ...]
    workspaces: dict[str, tuple[int, int, int, int]]
    symbols: dict[str, str]


@dataclass(frozen=True)
class _CProgram:
    """规范 C 定义、公开函数、工作区维数与资源 ABI 的整体发射输入。"""

    preamble: tuple[bytes, ...]
    definitions: tuple[_Definition, ...]
    public_functions: tuple[str, ...]
    workspaces: dict[str, tuple[int, int, int, int]]
    resource_abi_version: Literal[0, 1] = 0


@dataclass(frozen=True)
class _CSourcePlan:
    """完整符号计划与唯一物理归属；写盘前不依赖输出目录。"""

    program: _CProgram
    units: tuple[_CSourceFile, ...]

    def write(self, directory: Path, *, symbol_prefix: str) -> _CompilationUnitPlan:
        """按既定分单元计划写入 C 源码和头文件，交付编译单元描述。"""
        output = directory / "units"
        output.mkdir(exist_ok=True)
        records = self.program.definitions
        symbols = {d.name: symbol_prefix + d.name for d in records}
        symbols.update(
            (f"{name}_SZ_{kind}", f"{symbol_prefix}{name}_SZ_{kind}")
            for name in self.program.public_functions
            for kind in ("ARG", "RES", "IW", "W")
        )
        language = Language(tree_sitter_c.language())
        identifiers = Query(language, "(identifier) @symbol")
        parser = Parser(language)

        def bind(source: bytes) -> bytes:
            """重绑受控 C 定义中的标识符，字符串及大型数值载荷保持原字节。"""
            view, _ = _opaque_parse_view(source)
            tree = parser.parse(view)
            edits = []
            for node in (
                QueryCursor(identifiers).captures(tree.root_node).get("symbol", [])
            ):
                name = source[node.start_byte : node.end_byte].decode()
                if name in symbols:
                    edits.append(
                        (node.start_byte, node.end_byte, symbols[name].encode())
                    )
            return _rewrite(source, 0, len(source), edits)

        preamble = []
        for part in self.program.preamble:
            if part.startswith(b"#ifdef CASADI_CODEGEN_PREFIX"):
                continue
            tree = parser.parse(part)
            if tree.root_node.named_children:
                node = tree.root_node.named_children[0]
                name = node.child_by_field_name("name")
                if (
                    node.type == "preproc_def"
                    and name is not None
                    and part[name.start_byte : name.end_byte].decode() in symbols
                ):
                    continue
            preamble.append(bind(part))
        bound = {
            d.name: replace(
                d,
                name=symbols[d.name],
                declaration=bind(d.declaration),
                definition=bind(d.definition),
                dependencies=tuple(symbols[name] for name in d.dependencies),
            )
            for d in records
        }
        bound_units = tuple(
            replace(unit, definitions=tuple(bound[d.name] for d in unit.definitions))
            for unit in self.units
        )
        header = _UNIT_TEMPLATES.get_template("model_internal.h.jinja2").render(
            guard=f"FR_{symbol_prefix.upper()}INTERNAL_H",
            preamble=b"\n".join(preamble).decode(),
            declarations=b"\n".join(
                (b"static inline " if d.inline else b"") + d.declaration
                for d in bound.values()
            ).decode(),
            helpers=b"\n".join(
                b"static inline " + d.definition for d in bound.values() if d.inline
            ).decode(),
        )
        (output / "model_internal.h").write_bytes(header.encode())
        for unit in bound_units:
            with (directory / unit.source).open("wb") as stream:
                stream.write(b'#include "model_internal.h"\n\n')
                for definition in unit.definitions:
                    stream.write(definition.definition + b"\n\n")
        sources = tuple(unit.source for unit in self.units)
        metadata = {
            "version": 2,
            "symbol_prefix": symbol_prefix,
            "resource_abi_version": self.program.resource_abi_version,
            "with_mem": self.program.resource_abi_version == 0,
            "local_inline_helpers": [d.name for d in bound.values() if d.inline],
            "sources": sources,
            "units": [unit.metadata() for unit in bound_units],
            "public_functions": [
                {
                    "name": name,
                    "symbol": symbols[name],
                    "sz_arg": sizes[0],
                    "sz_res": sizes[1],
                    "sz_iw": sizes[2],
                    "sz_w": sizes[3],
                }
                for name, sizes in self.program.workspaces.items()
            ],
        }
        (output / "plan.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )
        (directory / "combined.c").write_text(
            _UNIT_TEMPLATES.get_template("combined.c.jinja2").render(sources=sources),
            encoding="utf-8",
        )
        public_header = directory / "combined.h"
        public_header.write_bytes(bind(public_header.read_bytes()))
        archive = directory / "c_units.zip"
        # 大表归档只打包；冷路径不额外做压缩。
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as bundle:
            for member in sorted(
                ["units/model_internal.h", "units/plan.json", *sources]
            ):
                bundle.write(directory / member, member)
        return _CompilationUnitPlan(
            sources, archive, bound_units, self.program.workspaces, symbols
        )


def _emit_c_units(
    functions: Sequence[ca.Function],
    directory: Path,
    *,
    symbol_prefix: str,
    resource_abi_version: Literal[0, 1] = 0,
) -> _CompilationUnitPlan:
    """默认保留 canonical/with_mem；资源ABI v1用紧凑描述和显式工作区。"""
    directory = _filesystem_path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    generator = ca.CodeGenerator(
        "combined.c",
        {
            "with_header": True,
            "with_mem": resource_abi_version == 0,
            "main": False,
            "force_canonical": resource_abi_version == 0,
        },
    )
    for function in functions:
        generator.add(function)
    if sys.platform == "win32":
        # CasADi 自己的文件流不承担 Unicode/长路径契约，由 Python 发布源码。
        with TemporaryDirectory(prefix="fr-cgen-") as temporary:
            generator.generate(temporary.replace("\\", "/") + "/")
            for name in ("combined.c", "combined.h"):
                _copy_file(
                    Path(temporary) / name,
                    directory / name,
                    stage="publish_casadi_source",
                )
    else:
        generator.generate(str(directory) + "/")
    generated_header = (directory / "combined.h").read_text(encoding="utf-8")
    sizes: dict[str, int] = {}
    expected_sizes = {
        f"{f.name()}_SZ_{kind}" for f in functions for kind in ("ARG", "RES", "IW", "W")
    }
    for line in generated_header.splitlines():
        if line.startswith("#define "):
            parts = line.split(maxsplit=2)
            if len(parts) == 3 and parts[1] in expected_sizes:
                sizes[parts[1]] = int(parts[2])
    workspaces = {
        f.name(): (
            sizes[f"{f.name()}_SZ_ARG"],
            sizes[f"{f.name()}_SZ_RES"],
            sizes[f"{f.name()}_SZ_IW"],
            sizes[f"{f.name()}_SZ_W"],
        )
        for f in functions
    }
    source = (directory / "combined.c").read_bytes()
    program = _analyze_c_program(
        source,
        tuple(f.name() for f in functions),
        workspaces,
        resource_abi_version=resource_abi_version,
    )
    if resource_abi_version == 1:
        program = _bind_required_resource_inputs(program, functions)
    return _plan_c_sources(program).write(directory, symbol_prefix=symbol_prefix)


def _bind_required_resource_inputs(
    program: _CProgram, functions: Sequence[ca.Function]
) -> _CProgram:
    """资源必须绑定：删除其空指针默认分支，不给资源区再分配等大零表。

    只按原 Function 的保留输入符号 native_resources 及 native_resources_*
    识别资源区和只读子视图，不依赖尺寸或生成器的局部变量名。
    公开入口拒绝空资源；普通输入的 nullable-zero 契约保留。AST 将每个
    剩余零表引用关联到实际输入尺寸，删除零表或缩至普通输入需要的大小。
    """
    graph = {f.name(): f for root in functions for f in root.find_functions(-1)}
    graph.update((f.name(), f) for f in functions)
    language = Language(tree_sitter_c.language())
    parser = Parser(language)
    conditionals = Query(language, "(conditional_expression) @conditional")
    identifiers = Query(language, "(identifier) @identifier")
    zero_count = 0
    records: list[_Definition] = []
    for definition in program.definitions:
        if definition.kind != "function":
            records.append(definition)
            continue
        function = graph.get(definition.logical_name or definition.name)
        source = definition.definition
        tree = parser.parse(source)
        resource_slots = (
            tuple(
                i
                for i in range(function.n_in())
                if function.mx_in(i).is_symbolic()
                and (
                    function.mx_in(i).name() == "native_resources"
                    or (
                        function.mx_in(i).name().startswith("native_resources_")
                        and not function.is_diff_in(i)
                    )
                )
            )
            if function is not None
            else ()
        )
        edits: list[tuple[int, int, bytes]] = []
        zero_references = 0
        for node in (
            QueryCursor(conditionals).captures(tree.root_node).get("conditional", [])
        ):
            alternative = node.child_by_field_name("alternative")
            if (
                alternative is None
                or source[alternative.start_byte : alternative.end_byte]
                != b"casadi_zeros"
            ):
                continue
            condition = node.child_by_field_name("condition")
            consequence = node.child_by_field_name("consequence")
            assert condition is not None and consequence is not None
            argument = condition.child_by_field_name("argument")
            index = condition.child_by_field_name("index")
            if (
                function is None
                or condition.type != "subscript_expression"
                or argument is None
                or source[argument.start_byte : argument.end_byte] != b"arg"
                or index is None
                or index.type != "number_literal"
            ):
                raise ValueError("Unsupported CasADi nullable input zero-buffer use")
            slot = int(source[index.start_byte : index.end_byte])
            zero_references += 1
            if slot in resource_slots:
                edits.append(
                    (
                        node.start_byte,
                        node.end_byte,
                        source[consequence.start_byte : consequence.end_byte],
                    )
                )
            else:
                zero_count = max(zero_count, function.nnz_in(slot))
        references = (
            QueryCursor(identifiers).captures(tree.root_node).get("identifier", [])
        )
        if (
            sum(
                source[n.start_byte : n.end_byte] == b"casadi_zeros" for n in references
            )
            != zero_references
        ):
            raise ValueError("Unsupported CasADi default zero-buffer reference")
        if definition.name in program.public_functions and resource_slots:
            body = tree.root_node.named_children[0].child_by_field_name("body")
            assert body is not None
            guard = " || ".join(f"!arg[{i}]" for i in resource_slots)
            edits.append(
                (
                    body.start_byte + 1,
                    body.start_byte + 1,
                    f"\n  if (!arg || {guard}) return 1;".encode(),
                )
            )
        rewritten = _rewrite(source, 0, len(source), edits)
        dependencies = definition.dependencies
        if b"casadi_zeros" not in rewritten:
            dependencies = tuple(d for d in dependencies if d != "casadi_zeros")
        records.append(
            replace(definition, definition=rewritten, dependencies=dependencies)
        )
    for record_index, definition in enumerate(records):
        if definition.name != "casadi_zeros":
            continue
        if zero_count == 0:
            del records[record_index]
        else:
            # The symbol and initializer are unchanged; only its declared bound
            # contracts to the maximum remaining, nullable ordinary input.
            bound = re.compile(rb"(?<=casadi_zeros)\[\d+\]")
            size = f"[{zero_count}]".encode()
            records[record_index] = replace(
                definition,
                declaration=bound.sub(size, definition.declaration),
                definition=bound.sub(size, definition.definition),
            )
        break
    return replace(program, definitions=tuple(records))


def _analyze_c_program(
    source: bytes,
    public_functions: tuple[str, ...],
    workspaces: dict[str, tuple[int, int, int, int]],
    *,
    resource_abi_version: Literal[0, 1] = 0,
) -> _CProgram:
    """读取受控 CodeGenerator 输出，在内存中完成声明与符号重绑。"""
    # 仅在解析视图屏蔽 C++ linkage 包装和导出宏，保留原始字节偏移。
    # 实际定义仍从原始源码提取，不改变函数体、浮点常量或可见性。
    parse_source, opaque_initializers = _opaque_parse_view(source)
    for marker in (b'extern "C" {', b'} /* extern "C" */', b"CASADI_SYMBOL_EXPORT "):
        parse_source = parse_source.replace(marker, b" " * len(marker))
    language = Language(tree_sitter_c.language())
    parser = Parser(language)
    tree = parser.parse(parse_source)
    if tree.root_node.has_error:
        raise ValueError("CasADi generated C is not a valid supported C syntax tree")

    definitions: list[tuple[Node, str, Literal["function", "data"], bytes, str]] = []
    header_parts: list[bytes] = []
    logical_name = ""
    for node in tree.root_node.named_children:
        text = source[node.start_byte : node.end_byte]
        if node.type == "comment":
            # CasADi 为内部 Function 定义附带数学函数名。仅用于可读计划，
            # 链接和依赖完全使用 AST 的 C 标识符。
            stripped = text.removeprefix(b"/*").strip()
            logical_name = (
                stripped.split(b":(", 1)[0].decode() if b":(" in stripped else ""
            )
            if not definitions:
                header_parts.append(text)
        elif node.type == "function_definition":
            declarator = node.child_by_field_name("declarator")
            body = node.child_by_field_name("body")
            assert declarator is not None and body is not None
            name = _declarator_name(declarator, source)
            signature = _external_text(node, source, end=body.start_byte).strip() + b";"
            definitions.append((node, name, "function", signature, logical_name))
            logical_name = ""
        elif node.type == "declaration":
            declarator = node.child_by_field_name("declarator")
            assert declarator is not None
            # 文件作用域的函数原型保持在共同头文件中，不产生第二个定义。
            if declarator.type == "function_declarator":
                header_parts.append(_external_text(node, source))
                continue
            name = _declarator_name(declarator, source)
            if declarator.type == "init_declarator":
                actual = declarator.child_by_field_name("declarator")
                assert actual is not None
                end = actual.end_byte
            else:
                end = declarator.end_byte
            declaration = (
                b"extern " + _external_text(node, source, end=end).strip() + b";"
            )
            definitions.append((node, name, "data", declaration, ""))
        elif node.type in {"type_definition", "struct_specifier", "enum_specifier"}:
            header_parts.append(text)
        elif node.type.startswith("preproc_"):
            # 生成器的文件级条件块只定义宏/头文件，不允许隐藏第二份定义。
            pending = list(node.named_children)
            while pending:
                child = pending.pop()
                if child.type in {"function_definition", "declaration"}:
                    raise ValueError(
                        "Conditional file-scope C definitions "
                        "require an explicit unit policy"
                    )
                pending.extend(child.named_children)
            if b'extern "C"' not in text:
                header_parts.append(text)
        else:
            raise ValueError(f"Unsupported generated C declaration: {node.type}")

    symbols = {name for _, name, _, _, _ in definitions}
    if len(symbols) != len(definitions):
        raise ValueError("Generated C has duplicate file-scope symbol definitions")
    shared, patches = _shared_constants(
        definitions, source, language, symbols, opaque_initializers
    )
    records: list[_Definition] = list(shared)
    identifiers = Query(language, "(identifier) @symbol")
    storage = Query(language, "(storage_class_specifier) @storage")
    for node, name, kind, declaration, logical in definitions:
        references: set[str] = set()
        captures = QueryCursor(identifiers).captures(node)
        for child in captures.get("symbol", []):
            identifier = source[child.start_byte : child.end_byte].decode()
            if identifier in symbols and identifier != name:
                references.add(identifier)
        body = node.child_by_field_name("body")
        local_static = body is not None and any(
            source[n.start_byte : n.end_byte] == b"static"
            for n in QueryCursor(storage).captures(body).get("storage", [])
        )
        kernel = name.startswith("casadi_f") and name[8:].isdigit()
        inline = (
            kind == "function"
            and name.startswith("casadi_")
            and not kernel
            and len(source[node.start_byte : node.end_byte]) <= _INLINE_HELPER_BYTES
            and not local_static
        )
        edits = patches.get(name, [])
        references.update(new.decode() for _, _, new in edits if new)
        records.append(
            _Definition(
                name,
                kind,
                declaration,
                _external_text(node, source, edits=edits),
                tuple(sorted(references)),
                logical,
                inline,
            )
        )

    return _CProgram(
        tuple(header_parts),
        tuple(records),
        public_functions,
        workspaces,
        resource_abi_version,
    )


def _plan_c_sources(program: _CProgram) -> _CSourcePlan:
    """按真实依赖确定物理源归属；此阶段不写文件。"""
    groups: dict[str, list[_Definition]] = {}
    for record in program.definitions:
        if record.inline:
            continue
        if record.kind == "data":
            filename = (
                f"data_{record.name}.c"
                if len(record.definition) > _LARGE_ARRAY_BYTES
                else "data.c"
            )
        elif record.name.startswith(program.public_functions):
            filename = "model_api.c"
        elif record.name.startswith("casadi_f") and record.name[8:].isdigit():
            filename = f"kernel_{record.name[8:]}.c"
        else:
            filename = f"helper_{record.name}.c"
        groups.setdefault(filename, []).append(record)
    owner = {
        record.name: filename
        for filename, records in groups.items()
        for record in records
    }
    owner.update(
        {
            record.name: "model_internal.h"
            for record in program.definitions
            if record.inline
        }
    )
    units = tuple(
        _CSourceFile(
            "units/" + filename,
            tuple(members),
            tuple(
                sorted(
                    {
                        "units/" + owner[dependency]
                        for member in members
                        for dependency in member.dependencies
                        if owner[dependency] != filename
                    }
                )
            ),
        )
        for filename, members in sorted(groups.items())
    )
    return _CSourcePlan(program, units)


def _restore_c_units(archive: Path, directory: Path) -> None:
    """从既有 artifact 文件角色恢复完整源码清单，不重新构造数学图。"""
    with zipfile.ZipFile(archive) as bundle:
        for name in bundle.namelist():
            path = Path(name)
            if (
                path.parts[:1] != ("units",)
                or len(path.parts) != 2
                or path.name in {".", ".."}
            ):
                raise ValueError(f"Invalid C unit archive path: {name!r}")
        bundle.extractall(directory)


_NUMBER = rb"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?[fFlLuU]*"
_NUMERIC_ITEM = re.compile(rb"\s*" + _NUMBER + rb"\s*(?:,|$)")
_WHITESPACE = re.compile(rb"\s*")
_ARRAY_PAYLOAD = re.compile(
    rb"static\s+const\s+(?:casadi_real|casadi_int|double|float|int)\s+"
    rb"(?P<name>[A-Za-z_][A-Za-z_0-9]*)\s*(?:\[[^;{}\]]*\]\s*)+=\s*\{(?P<values>[^{};]*)\}\s*;"
)


def _opaque_parse_view(source: bytes) -> tuple[bytes, dict[tuple[int, int], int]]:
    """仅让大型、纯数值数组在解析视图里成为一个占位元素。

    声明/花括号/字节偏移不变，实际发射仍读取原始字节。包含标识符、宏、
    调用或嵌套初始化的内容继续交给完整 C parser，不隐藏任何符号引用。
    """
    view = bytearray(source)
    counts: dict[tuple[int, int], int] = {}
    for match in _ARRAY_PAYLOAD.finditer(source):
        start, end = match.span("values")
        if end - start < _LARGE_ARRAY_BYTES:
            continue
        name = match.group("name")
        if name.startswith((b"casadi_c", b"casadi_s")) and name[8:].isdigit():
            # 这些保留符号由本次 CodeGenerator 直接从 DM/稀疏结构产生，
            # 不是任意 C 源码；数值 payload 的生产者已经给出了无符号依赖的契约。
            last = end - 1
            while source[last] in b" \t\r\n":
                last -= 1
            count = source.count(b",", start, end) + (source[last] != ord(","))
        else:
            # 其他常量逐 token 验证，不建立随元素数增长的正则回溯栈。
            cursor, count = start, 0
            valid = True
            while cursor < end:
                number = _NUMERIC_ITEM.match(source, cursor, end)
                if number is None:
                    valid = _WHITESPACE.fullmatch(source, cursor, end) is not None
                    break
                cursor = number.end()
                count += 1
            if not valid or not count:
                continue
        counts[(start - 1, end + 1)] = count
        view[start:end] = b"0" + b" " * (end - start - 1)
    return bytes(view), counts


def _declarator_name(node: Node, source: bytes) -> str:
    """从已解析 C 声明节点取得定义名；只识别声明器，不扫描函数体猜测符号。"""
    while node.type != "identifier":
        child = node.child_by_field_name("declarator")
        if child is None:
            raise ValueError(f"Unsupported C declarator: {node.type}")
        node = child
    return source[node.start_byte : node.end_byte].decode()


def _external_text(
    node: Node,
    source: bytes,
    *,
    end: int | None = None,
    edits: Sequence[tuple[int, int, bytes]] = (),
) -> bytes:
    """仅改变文件作用域 linkage；所有函数体及常量原字节保留。"""
    end = node.end_byte if end is None else end
    replacements = list(edits)
    for child in node.named_children:
        if child.type == "storage_class_specifier" and source[
            child.start_byte : child.end_byte
        ] in {b"static", b"inline"}:
            replacements.append((child.start_byte, child.end_byte, b""))
    return _rewrite(source, node.start_byte, end, replacements).lstrip()


def _rewrite(
    source: bytes, start: int, end: int, edits: Sequence[tuple[int, int, bytes]]
) -> bytes:
    """按不重叠字节区间应用编辑；越界或冲突修改立即失败，不重排未编辑源码。"""
    chunks: list[bytes] = []
    for left, right, replacement in sorted(edits):
        if left < start or right > end:
            raise ValueError("Overlapping or out-of-scope C symbol binding edits")
        chunks.extend((source[start:left], replacement))
        start = right
    chunks.append(source[start:end])
    return b"".join(chunks)


def _shared_constants(
    definitions: Sequence[tuple[Node, str, Literal["function", "data"], bytes, str]],
    source: bytes,
    language: Language,
    symbols: set[str],
    opaque_initializers: dict[tuple[int, int], int],
) -> tuple[list[_Definition], dict[str, list[tuple[int, int, bytes]]]]:
    """只合并编译器模板显式标记的、地址不可观察的只读数值表。

    普通用户/provider 的 C 局部静态对象不参与合并；地址或状态语义保持原样。
    相同表按完整类型/维度/字面值精确匹配，不做数值近似或额外内容哈希门禁。
    """
    declarations = Query(language, "(declaration) @declaration")
    identifiers = Query(language, "(identifier) @symbol")
    shared: list[_Definition] = []
    canonical: dict[bytes, _Definition] = {}
    patches: dict[str, list[tuple[int, int, bytes]]] = {}
    for function, function_name, kind, _, _ in definitions:
        if kind != "function":
            continue
        for declaration in (
            QueryCursor(declarations).captures(function).get("declaration", [])
        ):
            marker = declaration.prev_named_sibling
            if (
                marker is None
                or source[marker.start_byte : marker.end_byte]
                != b"/* flyruler:shared-readonly */"
            ):
                continue
            declarator = declaration.child_by_field_name("declarator")
            scope = declaration.parent
            if (
                declarator is None
                or declarator.type != "init_declarator"
                or scope is None
            ):
                raise ValueError("Invalid compiler shared-readonly declaration")
            array = declarator.child_by_field_name("declarator")
            value = declarator.child_by_field_name("value")
            if (
                array is None
                or array.type != "array_declarator"
                or value is None
                or value.type != "initializer_list"
            ):
                raise ValueError("Shared-readonly storage must be a literal array")
            if QueryCursor(identifiers).captures(value).get("symbol"):
                raise ValueError(
                    "Shared-readonly initializer must contain numeric constants"
                )
            identity = array
            while identity.type != "identifier":
                child = identity.child_by_field_name("declarator")
                assert child is not None
                identity = child
            local_name = source[identity.start_byte : identity.end_byte]
            qualifiers = {
                source[n.start_byte : n.end_byte] for n in declaration.named_children
            }
            if not {b"static", b"const"} <= qualifiers:
                raise ValueError("Shared-readonly array must be static const")
            # Marker 的声明作用域内只允许这一项同名声明，避免错误穿过 C 遮蔽边界。
            for other in (
                QueryCursor(declarations).captures(scope).get("declaration", [])
            ):
                other_decl = other.child_by_field_name("declarator")
                if (
                    other != declaration
                    and other_decl is not None
                    and _declarator_name(other_decl, source).encode() == local_name
                ):
                    raise ValueError("Shared-readonly identifiers cannot be shadowed")
            canonical_edits = [(identity.start_byte, identity.end_byte, b"shared")]
            if array.child_by_field_name("size") is None:
                canonical_edits.append(
                    (
                        array.end_byte - 1,
                        array.end_byte - 1,
                        str(
                            opaque_initializers.get(
                                (value.start_byte, value.end_byte),
                                value.named_child_count,
                            )
                        ).encode(),
                    )
                )
            key = _external_text(declaration, source, edits=canonical_edits)
            record = canonical.get(key)
            if record is None:
                index = len(shared)
                while f"fr_shared_{local_name.decode()}_{index}" in symbols:
                    index += 1
                name = f"fr_shared_{local_name.decode()}_{index}"
                edits = [
                    (a, b, name.encode() if replacement == b"shared" else replacement)
                    for a, b, replacement in canonical_edits
                ]
                definition = _external_text(declaration, source, edits=edits)
                prototype = (
                    b"extern "
                    + _external_text(
                        declaration, source, end=array.end_byte, edits=edits
                    ).rstrip()
                    + b";"
                )
                record = _Definition(name, "data", prototype, definition, (), "", False)
                canonical[key] = record
                symbols.add(name)
                shared.append(record)
            edits = patches.setdefault(function_name, [])
            edits.append((declaration.start_byte, declaration.end_byte, b""))
            for identifier in (
                QueryCursor(identifiers).captures(scope).get("symbol", [])
            ):
                if (
                    declaration.start_byte
                    <= identifier.start_byte
                    < declaration.end_byte
                ):
                    continue
                if source[identifier.start_byte : identifier.end_byte] == local_name:
                    edits.append(
                        (
                            identifier.start_byte,
                            identifier.end_byte,
                            record.name.encode(),
                        )
                    )
    return shared, patches

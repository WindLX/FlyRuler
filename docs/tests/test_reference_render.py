from __future__ import annotations

import unittest
from pathlib import Path

from griffe import Class, Module, TypeAlias

from fly_ruler_docs_tools.reference.generate import (
    clean_field_value,
    escape_cell,
    render_internal_types,
    render_object,
    render_operator_table,
    render_page,
    render_signature,
)
from fly_ruler_docs_tools.reference.packages import load_package_roots
from fly_ruler_docs_tools.reference.public_surface import (
    collect_modules,
    documented_modules,
    page_path,
    resolved,
)


class ReferenceRenderTests(unittest.TestCase):
    core: Module

    @classmethod
    def setUpClass(cls) -> None:
        roots = load_package_roots(["fly_ruler_core"])
        cls.core = roots["fly_ruler_core"]

    def test_compilation_documents_program_boundaries(self) -> None:
        compiler = self.core.members["compiler"]
        prepare = "\n".join(render_object(compiler.members["prepare"], 3, ""))
        compile = "\n".join(render_object(compiler.members["compile"], 3, ""))
        self.assertIn("ModelProgram", prepare)
        self.assertIn("ModelSettings", prepare)
        self.assertIn("TargetProgram", compile)
        self.assertIn("CompileOptions", compile)
        self.assertIn("OperationContext", compile)
        self.assertIn("target=targets.casadi", compile)
        self.assertNotIn(r"target=targets.casadi \| None = None", compile)

    def test_root_reference_links_to_declaration_contract_without_duplicating_it(
        self,
    ) -> None:
        """聚合入口链接到公开声明页，签名与详细说明只在所属页展开。"""
        found: dict[str, Module] = {}
        collect_modules(self.core, found)
        documented = documented_modules(self.core, found)
        pages = {name: page_path(module) for name, module in documented.items()}
        root = render_page(self.core, documented, pages)
        api = render_page(documented["fly_ruler_core.api"], documented, pages)
        self.assertIn("[`block`](api/index.md#block)", root)
        self.assertIn("[`math`](api/index.md#math)", root)
        self.assertNotIn("### `block`", root)
        self.assertNotIn("#### `sin`", root)
        self.assertIn("### `block`", api)
        self.assertIn("#### `sin`", api)

    def test_runtime_loading_documents_target_or_path(self) -> None:
        runtime = self.core.members["runtime"]
        rendered = "\n".join(render_object(runtime.members["bind"], 3, ""))
        self.assertIn("TargetProgram", rendered)
        self.assertIn("Path", rendered)
        self.assertIn("RuntimeInstance", rendered)

    def test_bound_program_documents_execution_not_compile_state(self) -> None:
        program = resolved(self.core.members["runtime"].members["BoundProgram"])
        self.assertIsInstance(program, Class)
        assert isinstance(program, Class)
        parameters = [parameter.name for parameter in program.parameters]
        rendered = "\n".join(render_object(program, 3, ""))

        self.assertIn("#### `functions`", rendered)
        self.assertIn("#### `casadi`", rendered)
        self.assertNotIn("source_code", rendered)
        self.assertNotIn("_analysis", rendered)
        self.assertNotIn("#### `__init__`", rendered)
        self.assertEqual(render_signature(program), "class BoundProgram")
        self.assertEqual(
            parameters, [parameter.name for parameter in program.parameters]
        )
        self.assertEqual(parameters, ["self", "functions", "casadi"])

    def test_builtin_target_pages_use_public_path_without_private_members(self) -> None:
        targets = self.core.members["targets"]

        for name in ("numpy", "jax", "casadi"):
            rendered = "\n".join(render_object(targets.members[name], 3, ""))
            self.assertIn(f"targets.{name}", rendered)
            self.assertNotIn("_BuiltinTarget", rendered)
            self.assertNotIn("name:", rendered)

    def test_result_objects_hide_constructor_but_keep_supported_members(self) -> None:
        runtime = self.core.members["runtime"]
        rendered = "\n".join(render_object(runtime.members["BatchModel"], 3, ""))

        self.assertIn("class BatchModel", rendered)
        self.assertIn("#### `batch_size`", rendered)
        self.assertIn("#### `continuous_fn`", rendered)
        self.assertNotIn("#### `__init__`", rendered)
        self.assertNotIn("_runtime_owner", rendered)

        batch_view = "\n".join(
            render_object(runtime.members["BatchVariableView"], 3, "")
        )
        self.assertIn("#### `batch_size`", batch_view)
        self.assertIn("#### `read`", batch_view)
        self.assertNotIn("_defaults", batch_view)
        self.assertNotIn("#### `__init__`", batch_view)

        for module, name, supported_member in (
            (runtime, "RuntimeInstance", "continuous_fn"),
            (self.core.members["artifacts"], "Artifact", "file"),
            (self.core.members["artifacts"], "SourceProject", "output_dir"),
            (self.core.members["operation"], "CompilationReport", "events"),
        ):
            result = "\n".join(render_object(module.members[name], 3, ""))
            self.assertIn(f"class {name}", result)
            self.assertIn(f"#### `{supported_member}`", result)
            self.assertNotIn("#### `__init__`", result)
            self.assertNotIn("_runtime_owner", result)

        functions = runtime.members["RuntimeFunctions"]
        self.assertIn("continuous_fn", render_signature(functions))

    def test_user_construction_and_public_protocol_signatures_remain(self) -> None:
        settings = self.core.members["ModelSettings"]
        signature = render_signature(settings)
        self.assertIn("integrator: str", signature)
        self.assertIn("dt: float", signature)

        native_batch = self.core.members["targets"].members["NativeBatchTarget"]
        self.assertIn("batch_size: int", render_signature(native_batch))

        generator = self.core.members["codegen"].members["protocols"].members
        execution = self.core.members["runtime"].members["protocols"].members
        self.assertIn("Protocol", render_signature(generator["BackendGenerator"]))
        self.assertIn("Protocol", render_signature(execution["RuntimeOps"]))

    def test_signal_operator_table_has_descriptions_and_literal_dunder_names(
        self,
    ) -> None:
        signal = resolved(self.core.members["api"].members["types"].members["Signal"])
        self.assertIsNotNone(signal)
        table = render_operator_table(signal)
        rows = [line for line in table if line.startswith("| <code>")]

        self.assertEqual(len(rows), 22)
        for row in rows:
            with self.subTest(row=row):
                self.assertNotIn("| — |", row)
                self.assertIn("&#95;&#95;", row)
        self.assertIn("逐元素乘法", "\n".join(rows))
        self.assertIn("矩阵乘法", "\n".join(rows))

    def test_pydantic_field_defaults_survive_keyword_and_nested_values(self) -> None:
        for declaration, expected in (
            ("Field(default=1, gt=0)", "1"),
            ("Field(default=None, description='optional')", "None"),
            ("Field(default=(1, 2), description='shape')", "(1, 2)"),
            ("Field([1, 2], description='vector')", "[1, 2]"),
            ("Field(description='required')", ""),
            ("Field(..., gt=0)", ""),
            ("Field(default_factory=list)", "[]"),
        ):
            with self.subTest(declaration=declaration):
                self.assertEqual(clean_field_value(declaration), expected)

    def test_table_code_escapes_dunder_names_without_changing_other_code(self) -> None:
        self.assertEqual(
            escape_cell("`__add__`"),
            "<code>&#95;&#95;add&#95;&#95;</code>",
        )
        self.assertEqual(escape_cell("`a_b`"), "<code>a_b</code>")
        self.assertEqual(escape_cell("`x < y | z`"), r"<code>x &lt; y \| z</code>")

    def test_math_and_resource_namespaces_keep_their_full_methods(self) -> None:
        api = self.core.members["api"]
        math = "\n".join(render_object(api.members["math"], 3, ""))
        resource = "\n".join(render_object(api.members["resource"], 3, ""))

        self.assertIn("#### `sin`", math)
        self.assertIn("#### `update_at`", math)
        self.assertIn("#### `call`", math)
        self.assertNotIn("#### `custom_call`", math)
        self.assertIn("#### `interpolator`", resource)

    def test_internal_alias_table_is_independent_of_member_scan_order(self) -> None:
        outputs = []
        for names in (("Zed", "Alpha"), ("Alpha", "Zed")):
            module = Module("fly_ruler_std", filepath=Path("fly_ruler_std/__init__.py"))
            module.exports = set()
            for name in names:
                module.set_member(name, TypeAlias(name, value="float"))
            module.set_member("Unused", TypeAlias("Unused", value="int"))
            rendered = "\n".join(render_internal_types(module, "Zed Alpha"))
            self.assertNotIn("Unused", rendered)
            self.assertLess(rendered.index("Alpha"), rendered.index("Zed"))
            outputs.append(rendered)
        self.assertEqual(outputs[0], outputs[1])


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import unittest
from pathlib import Path

from griffe import Class, Function, Module, TypeAlias

from fly_ruler_docs.reference.generate import (
    clean_field_value,
    escape_cell,
    render_internal_types,
    render_object,
    render_operator_table,
    render_signature,
)
from fly_ruler_docs.reference.packages import load_package_roots
from fly_ruler_docs.reference.public_surface import resolved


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

    def test_runtime_loading_documents_target_or_path(self) -> None:
        artifacts = self.core.members["artifacts"]
        rendered = "\n".join(render_object(artifacts.members["load_runtime"], 3, ""))
        self.assertIn("TargetProgram", rendered)
        self.assertIn("Path", rendered)
        self.assertIn("RuntimeInstance", rendered)

    def test_backend_program_signature_hides_private_compile_state(self) -> None:
        program = resolved(self.core.members["codegen"].members["BackendProgram"])
        self.assertIsInstance(program, Class)
        assert isinstance(program, Class)
        initializer = program.members["__init__"]
        assert isinstance(initializer, Function)
        parameters = [parameter.name for parameter in initializer.parameters]
        rendered = "\n".join(render_object(program, 3, ""))

        for name in (
            "source_code",
            "runtime_functions",
            "casadi_functions",
            "flow_nonzero_fn",
        ):
            self.assertIn(name, rendered)
        for name in ("_analysis", "_operator_requirements", "_casadi_block_plan"):
            self.assertNotIn(name, rendered)
        self.assertEqual(parameters, [p.name for p in initializer.parameters])
        self.assertIn("_analysis", parameters)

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
            (self.core.members["projects"], "SourceProject", "output_dir"),
            (self.core.members["progress"], "CompilationReport", "events"),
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

        backend_spec = self.core.members["backend_spec"].members
        self.assertIn("Protocol", render_signature(backend_spec["BackendGenerator"]))
        self.assertIn("Protocol", render_signature(backend_spec["RuntimeOps"]))

    def test_signal_operator_table_has_descriptions_and_literal_dunder_names(
        self,
    ) -> None:
        signal = resolved(self.core.members["modeling_types"].members["Signal"])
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

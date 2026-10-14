from __future__ import annotations

import unittest

from griffe import Module

from fly_ruler_docs.reference.generate import render_object, render_signature
from fly_ruler_docs.reference.packages import load_package_roots


class ReferenceRenderTests(unittest.TestCase):
    core: Module

    @classmethod
    def setUpClass(cls) -> None:
        roots = load_package_roots(["fly_ruler_core"])
        cls.core = roots["fly_ruler_core"]

    def test_compiler_overloads_pair_public_targets_with_return_models(self) -> None:
        compiler = self.core.members["compiler"].members["Compiler"]
        rendered = "\n".join(render_object(compiler.members["compile"], 3, ""))

        for target, result in (
            ("fr.targets.numpy", "CompiledModel[NumpyArray]"),
            ("fr.targets.jax", "CompiledModel[JaxArray]"),
            ("fr.targets.casadi", "CasadiModel"),
            ("PythonTarget[ArrayT]", "CompiledModel[ArrayT]"),
            ("TorchTarget", "TorchModel"),
            ("NativeTarget", "NativeModel"),
            ("NativeBatchTarget", "BatchModel"),
        ):
            self.assertIn(target, rendered)
            self.assertIn(result, rendered)
        self.assertEqual(rendered.count("compile(source:"), 7)
        self.assertNotIn("_BuiltinTarget", rendered)
        self.assertNotIn("target: object", rendered)
        self.assertIn("fr.targets.numpy \\| fr.targets.jax", rendered)
        self.assertIn("见上方重载表", rendered)
        self.assertNotIn("| <code>object</code> |", rendered)
        self.assertEqual(rendered.count("<code>CompiledModel[NumpyArray] \\|"), 1)

    def test_load_overloads_hide_builtin_target_implementation(self) -> None:
        compiler = self.core.members["compiler"].members["Compiler"]
        rendered = "\n".join(render_object(compiler.members["load"], 3, ""))

        for target in ("fr.targets.numpy", "fr.targets.jax", "fr.targets.casadi"):
            self.assertIn(target, rendered)
        for result in ("CompiledModel[NumpyArray]", "CasadiModel", "BatchModel"):
            self.assertIn(result, rendered)
        self.assertNotIn("_BuiltinTarget", rendered)

    def test_root_compiler_alias_keeps_overloads_in_the_export_page(self) -> None:
        rendered = "\n".join(render_object(self.core.members["Compiler"], 3, ""))

        self.assertEqual(rendered.count("compile(source:"), 7)
        self.assertEqual(rendered.count("load(path:"), 7)
        self.assertIn("fr.targets.numpy", rendered)
        self.assertNotIn("_BuiltinTarget", rendered)

    def test_builtin_target_pages_use_public_path_without_private_members(self) -> None:
        targets = self.core.members["targets"]

        for name in ("numpy", "jax", "casadi"):
            rendered = "\n".join(render_object(targets.members[name], 3, ""))
            self.assertIn(f"fr.targets.{name}", rendered)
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
            (runtime, "CompiledModel", "continuous_fn"),
            (self.core.members["artifacts"], "Artifact", "file"),
            (self.core.members["artifacts"], "CodegenProject", "output_dir"),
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
        compiler_spec = self.core.members["compiler"].members["CompilerSpec"]
        signature = render_signature(compiler_spec)
        self.assertIn("integrator: str", signature)
        self.assertIn("dt: float", signature)

        native_batch = self.core.members["targets"].members["NativeBatchTarget"]
        self.assertIn("batch_size: int", render_signature(native_batch))

        backend_spec = self.core.members["backend_spec"].members
        self.assertIn("Protocol", render_signature(backend_spec["BackendGenerator"]))
        self.assertIn("Protocol", render_signature(backend_spec["RuntimeOps"]))

    def test_math_and_resource_namespaces_keep_their_full_methods(self) -> None:
        api = self.core.members["api"]
        math = "\n".join(render_object(api.members["math"], 3, ""))
        resource = "\n".join(render_object(api.members["resource"], 3, ""))

        self.assertIn("#### `sin`", math)
        self.assertIn("#### `update_at`", math)
        self.assertIn("#### `call`", math)
        self.assertNotIn("#### `custom_call`", math)
        self.assertIn("#### `interpolator`", resource)


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import patch

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.codegen.options import CompileOptions


@fr.block
def TargetPlant():
    u = fr.input("u", 1)
    x = fr.state("x", 1)
    fr.output("y", x)
    fr.dynamics({x: u})


@fr.system
def TargetSystem():
    u = fr.input("u", 1)
    plant = TargetPlant("plant")
    u >> plant.u
    fr.export(y=plant.y)


def test_numpy_target_cache_off_compiles_without_creating_cache(tmp_path: Path) -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(TargetSystem.build("TargetSystem")),
            target=targets.numpy,
        )
    )

    assert isinstance(model, runtime.RuntimeInstance)
    assert model.target_program.path.is_dir()
    assert not list(tmp_path.iterdir())
    result = model.discrete_fn(
        0.0,
        model.x.build({"Root.plant::x": [1.0]}),
        model.xd.build(),
        model.u.build({"Root::u": [2.0]}),
        model.p.build(),
    )
    assert result.x_next.shape == (1,)


def test_casadi_target_returns_dm_and_symbolic_views() -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(TargetSystem.build("TargetSystem")),
            target=targets.casadi,
        )
    )

    assert isinstance(model, runtime.CasadiModel)
    assert model.function_set.continuous.name() == "continuous_fn"
    dm_result = model.continuous_fn(
        0.0, ca.DM([1.0]), ca.DM.zeros(0), ca.DM([2.0]), ca.DM.zeros(0)
    )
    assert isinstance(dm_result.xdot, ca.DM)
    discrete_result = model.discrete_fn(
        0.0, ca.DM([1.0]), ca.DM.zeros(0), ca.DM([2.0]), ca.DM.zeros(0)
    )
    assert isinstance(discrete_result.x_next, ca.DM)
    sx_state = ca.SX.sym("state", 1)
    sx_result = model.sx.continuous_fn(
        0.0, sx_state, ca.SX.zeros(0), ca.SX([2.0]), ca.SX.zeros(0)
    )
    mx_state = ca.MX.sym("state_mx", 1)
    mx_result = model.mx.continuous_fn(
        0.0, mx_state, ca.MX.zeros(0), ca.MX([2.0]), ca.MX.zeros(0)
    )
    assert isinstance(sx_result.xdot, ca.SX)
    assert isinstance(mx_result.xdot, ca.MX)


def test_jax_target_returns_named_result_values() -> None:
    pytest.importorskip("jax")
    import jax.numpy as jnp

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(TargetSystem.build("TargetSystem")),
            target=targets.jax,
        )
    )
    result = model.discrete_fn(
        0.0, jnp.ones((1,)), jnp.empty((0,)), jnp.ones((1,)), jnp.empty((0,))
    )
    assert tuple(result._fields) == ("x_next", "xd_next", "y", "effects")
    assert result.x_next.shape == (1,)


def test_casadi_warm_restore_uses_persisted_functions(tmp_path: Path) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                TargetSystem.build("TargetSystem"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    with patch(
        "fly_ruler_core.codegen.casadi.functions._build_graph",
        side_effect=AssertionError("warm restore must load serialized Functions"),
    ):
        restored = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    TargetSystem.build("TargetSystem"),
                    settings=compiler_settings,
                    context=compiler_context,
                ),
                target=targets.casadi,
                options=compiler_options,
                context=compiler_context,
            )
        )

    value = restored.discrete_fn(
        0.0, ca.DM([1.0]), ca.DM.zeros(0), ca.DM([2.0]), ca.DM.zeros(0)
    )
    assert isinstance(value.x_next, ca.DM)
    np.testing.assert_allclose(np.asarray(value.x_next).reshape(-1), [1.02])


def test_cpp_export_stages_output_and_requires_overwrite(tmp_path: Path) -> None:
    compiler_context = core.OperationContext()
    output_dir = tmp_path / "cpp"
    project = core.projects.export(
        core.compiler.prepare(TargetSystem.build("TargetSystem")),
        target=targets.CppTarget(),
        output_dir=output_dir,
        context=compiler_context,
    )

    assert project.target == "cpp_project"
    assert project.artifact is not None
    assert (output_dir / "generated" / "combined.c").is_file()
    assert (output_dir / "metadata" / "model_info.json").is_file()
    subprocess.run(
        ["cmake", "-S", str(output_dir), "-B", str(tmp_path / "cpp-build")],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [
            "cmake",
            "--build",
            str(tmp_path / "cpp-build"),
            "--target",
            "flyruler_model_smoke",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        [str(tmp_path / "cpp-build" / "flyruler_model_smoke")],
        check=True,
        capture_output=True,
        text=True,
    )
    with pytest.raises(FileExistsError):
        core.projects.export(
            core.compiler.prepare(TargetSystem.build("TargetSystem")),
            target=targets.CppTarget(),
            output_dir=output_dir,
            context=compiler_context,
        )
    core.projects.export(
        core.compiler.prepare(TargetSystem.build("TargetSystem")),
        target=targets.CppTarget(),
        output_dir=output_dir,
        overwrite=True,
        context=compiler_context,
    )


def test_restored_casadi_bundle_converts_and_exports_without_source(
    tmp_path: Path,
) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    compiled = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                TargetSystem.build("TargetSystem"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    bundle = core.artifacts.save(
        compiled.target_program, output_dir=tmp_path / "bundle"
    )
    restored = runtime.bind(bundle)

    native = runtime.bind(
        core.compiler.compile(
            restored.program,
            target=targets.NativeTarget(),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=restored.target_program.description.prune_unused
            ),
        )
    )
    value = native.discrete_fn(
        0.0,
        np.array([1.0]),
        np.empty((0,)),
        np.array([2.0]),
        native.p.build(),
    )
    np.testing.assert_allclose(value.x_next, [1.02])

    output_dir = tmp_path / "restored-cpp"
    project = core.projects.export(
        restored.target_program,
        target=targets.CppTarget(),
        output_dir=output_dir,
        context=compiler_context,
    )
    assert project.target == "cpp_project"
    assert (output_dir / "generated" / "combined.c").is_file()


def test_px4_export_separates_module_generated_and_metadata_files(
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "px4-module"
    project = core.projects.export(
        core.compiler.prepare(TargetSystem.build("TargetSystem")),
        target=targets.Px4Target(),
        output_dir=output_dir,
    )
    module_dir = output_dir / "src" / "modules" / "flyruler_model"

    assert project.target == "px4_module"
    assert (module_dir / "generated" / "combined.c").is_file()
    assert (module_dir / "metadata" / "model_info.json").is_file()
    assert (module_dir / "flyruler_model.cpp").is_file()

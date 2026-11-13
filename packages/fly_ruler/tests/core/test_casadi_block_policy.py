"""Block 表示选择必须驱动真实函数，且与符号调用方和缓存一致。"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.codegen import BackendCapabilityError
from fly_ruler_core.codegen import options as casadi_options
from fly_ruler_core.codegen.casadi.blocks import _initialize_block_functions
from fly_ruler_core.model.assets import _PAYLOADS
from fly_ruler_core.operators._binding import _bind_calls
from fly_ruler_core.operators._requirements import _restore_requirements


def _system(size=1, *, matrix=False, duplicate=False, prune=False):
    @fr.block
    def Calculation():
        u = fr.input("u", size)
        if matrix:
            a = fr.param("a", default=np.eye(size))
            y = a @ u
        else:
            y = fr.math.sin(u)
        fr.output("y", y)
        if duplicate:
            fr.output("other", fr.math.sin(u))

    @fr.system
    def System():
        u = fr.input("u", size)
        b = Calculation("calc")
        u >> b.u
        fr.export(y=b.y)
        if duplicate:
            fr.export(other=b.other)
        if prune:
            unused = Calculation("unused")
            u >> unused.u

    return System.build("Root")


def _compile(source, options=None, prune_unused=True):
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(source),
            target=targets.casadi,
            options=core.CompileOptions(
                casadi=options or casadi_options.CasadiOptions(),
                prune_unused=prune_unused,
            ),
        )
    )


def _decision(model, path="Root.calc"):
    return next(
        event.details
        for event in model.compilation_report.events
        if event.stage == "casadi_block" and event.details["path"] == path
    )


def _kernels(model):
    namespace = {
        "_EXTERNAL_PAYLOADS": _PAYLOADS.collect(
            model.program.plan.resources, assets=model.program.assets
        )
    }
    exec(
        model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(encoding="utf-8"),
        namespace,
    )
    namespace["_CALLS"] = _bind_calls(
        _restore_requirements(namespace["_OPERATOR_REQUIREMENTS"])
    )
    return _initialize_block_functions(namespace)


def test_immutable_options():
    overrides = {"Root.calc": "sx"}
    options = casadi_options.CasadiOptions(overrides=overrides)
    overrides["Root.calc"] = "mx"
    assert options.overrides["Root.calc"] == "sx"
    with pytest.raises(TypeError):
        options.overrides["Root.calc"] = "mx"
    with pytest.raises(FrozenInstanceError):
        options.block_mode = "mx"


@pytest.mark.parametrize(
    "options",
    [
        {"block_mode": "expand"},
        {"overrides": {"Root.calc": "auto"}},
        {"overrides": {"Root.*": "sx"}},
    ],
)
def test_invalid_configuration(options):
    with pytest.raises(ValueError):
        casadi_options.CasadiOptions(**options)


@pytest.mark.parametrize("path", ["Root", "Root.Calc", "Root.calc.child"])
def test_invalid_override_is_a_diagnostic(path):
    with pytest.raises(BackendCapabilityError) as error:
        _compile(_system(), casadi_options.CasadiOptions(overrides={path: "mx"}))
    assert error.value.path == path
    assert error.value.operation == "block_mode"


@pytest.mark.parametrize("size,expected,cost", [(341, "sx", 1023), (342, "mx", 1026)])
def test_budget_boundary_and_unique_expression_nodes(size, expected, cost):
    # Continuous、端点与纯观测是三个实际阶段；每阶段两个 sin 节点语义 CSE。
    model = _compile(_system(size, duplicate=True))
    decision = _decision(model)
    assert decision["mode"] == expected
    assert decision["cost"] == cost
    assert decision["budget"] == 1024
    assert all(kernel.is_a(expected.upper() + "Function") for kernel in _kernels(model))


def test_matrix_protection_and_pruned_exact_override():
    model = _compile(
        _system(3, matrix=True, prune=True),
        casadi_options.CasadiOptions(overrides={"Root.unused": "sx"}),
    )
    assert _decision(model)["mode"] == "mx"
    assert "matmul" in _decision(model)["reason"]
    assert _decision(model, "Root.unused")["pruned"]
    assert all(kernel.is_a("MXFunction") for kernel in _kernels(model))


@pytest.mark.parametrize("mode", ["mx", "sx"])
@pytest.mark.parametrize("symbol", ["MX", "SX"])
def test_override_drives_representation_and_symbolic_views(mode, symbol):
    model = _compile(
        _system(3, matrix=True),
        casadi_options.CasadiOptions(overrides={"Root.calc": mode}),
    )
    assert all(kernel.is_a(mode.upper() + "Function") for kernel in _kernels(model))
    assert _decision(model)["source"] == "override"
    view = model.mx if symbol == "MX" else model.sx
    z = (ca.MX if symbol == "MX" else ca.SX).sym("z", 12)
    # p 矩阵按行主序打包；同时对矩阵和向量求导，不能冻结默认 eye。
    matrix = ca.reshape(z[3:], 3, 3).T
    result = view.continuous_fn(
        0,
        view.x.build(),
        view.xd.build(),
        view.u.build({"Root::u": z[:3]}),
        view.p.build({"Root.calc::a": matrix}),
    ).y
    expected = matrix @ z[:3]
    direction = ca.DM(np.linspace(0.1, 0.9, 12))

    def outputs(y):
        return [
            y,
            ca.jacobian(y, z),
            ca.jtimes(y, z, direction),
            ca.jtimes(y, z, ca.DM.ones(3), True),
            ca.jtimes(ca.gradient(ca.sumsqr(y), z), z, direction),
        ]

    actual = ca.Function("actual", [z], outputs(result))
    reference = ca.Function("reference", [z], outputs(expected))
    point = np.linspace(-0.4, 0.8, 12)
    for a, b in zip(actual(point), reference(point), strict=True):
        np.testing.assert_allclose(a, b, atol=1e-13)
    np.testing.assert_allclose(
        ca.Function(
            "defaults", [], [view.p.read(view.p.default(), by="path")["Root.calc::a"]]
        )()["o0"],
        np.eye(3),
    )


def test_configuration_cache_identity_and_saved_report(tmp_path):
    source = _system()
    models = []
    for options in (
        casadi_options.CasadiOptions(),
        casadi_options.CasadiOptions(block_mode="mx"),
        casadi_options.CasadiOptions(overrides={"Root.calc": "sx"}),
    ):
        compiler_settings, compiler_options, compiler_context = (
            core.ModelSettings(),
            core.CompileOptions(casadi=options),
            core.OperationContext(store=tmp_path / "cache"),
        )
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    source, settings=compiler_settings, context=compiler_context
                ),
                target=targets.casadi,
                options=compiler_options,
                context=compiler_context,
            )
        )
        cached = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    source, settings=compiler_settings, context=compiler_context
                ),
                target=targets.casadi,
                options=compiler_options,
                context=compiler_context,
            )
        )
        assert cached.artifact.cache_hit
        assert _decision(cached) == _decision(model)
        saved = core.artifacts.save(
            model.target_program, output_dir=tmp_path / str(len(models))
        )
        restored = runtime.bind(saved)
        assert restored.target_program.options.casadi == options
        assert _decision(restored) == _decision(model)
        models.append(model)
    assert len({model.artifact.key for model in models}) == 3


def test_forced_sx_unknown_callback_reports_block_and_operation():
    from fly_ruler_core.codegen.casadi.blocks import _choose_block
    from fly_ruler_core.codegen.python.expression_program import (
        _build_expression_program,
    )

    # 动态 get_at 没有声明 SX 展开能力，不能通过捕获异常偷偷退回 MX。
    @fr.block
    def Dynamic():
        u = fr.input("u", 3)
        i = fr.input("index", 1)
        fr.output("y", fr.math.get_at(u, i))

    @fr.system
    def System():
        u = fr.input("u", 3)
        i = fr.input("i", 1)
        b = Dynamic("calc")
        u >> b.u
        i >> b.index
        fr.export(y=b.y)

    source = System.build("Root")
    with pytest.raises(BackendCapabilityError) as error:
        _compile(source, casadi_options.CasadiOptions(block_mode="sx"))
    assert error.value.operation == "get_at"
    assert error.value.path == "Root.calc"
    plan = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(source),
            target=targets.numpy,
        )
    ).program.plan
    block = plan.block_program("Root.calc")
    program = _build_expression_program(list(block.input_outputs.items()))
    assert (
        _choose_block("Root.calc", [program], casadi_options.CasadiOptions()).mode
        == "mx"
    )


def test_valid_block_paths_with_consecutive_underscores():
    @fr.block
    def Calculation():
        value = fr.input("value", 1)
        fr.output("y", fr.math.sin(value))

    @fr.system
    def System():
        value = fr.input("value", 1)
        block = Calculation("__calc__")
        value >> block.value
        fr.export(y=block.y)

    model = _compile(System.build("Root__"))
    assert _decision(model, "Root.__calc__")["mode"] == "sx"
    np.testing.assert_allclose(
        model.continuous_fn(0, [], [], [0.2], []).y, [[np.sin(0.2)]]
    )


@pytest.mark.parametrize("mode", ["mx", "sx"])
def test_input_free_constant_kernel_has_the_requested_function_type(mode):
    @fr.block
    def Constant():
        fr.output("y", fr.math.vector([1.0, 2.0]))

    @fr.system
    def System():
        constant = Constant("constant")
        fr.export(y=constant.y)

    model = _compile(
        System.build("Root"), casadi_options.CasadiOptions(block_mode=mode)
    )
    assert all(kernel.is_a(mode.upper() + "Function") for kernel in _kernels(model))
    np.testing.assert_allclose(model.continuous_fn(0, [], [], [], []).y, [[1.0], [2.0]])


def test_identical_phases_reuse_one_block_kernel_body():
    model = _compile(_system(64))
    kernels = _kernels(model)
    assert len(kernels) == 1
    assert "_final_" not in kernels[0].name()
    # 每次仍用当前调用输入求值，不缓存 continuous 的旧结果。
    for value in (0.2, 0.8):
        np.testing.assert_allclose(
            model.discrete_fn(0, [], [], np.full(64, value), []).y,
            np.full((64, 1), np.sin(value)),
        )

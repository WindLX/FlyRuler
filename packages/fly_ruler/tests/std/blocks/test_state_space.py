"""普通 SS 与 LPV 的公开契约、数学、资源、求导与归档回归。"""

import inspect

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, OperationContext, artifacts, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_std.blocks import continous
from fly_ruler_std.blocks.continous import (
    LPVStateSpace,
    LPVStateSpaceConfig,
    StateSpace,
    StateSpaceConfig,
)
from pydantic import ValidationError


@pytest.fixture(scope="module", autouse=True)
def jax_double_precision():
    import jax

    with jax.enable_x64():
        yield


def matrices(lpv=False):
    A = np.array([[0.0, 1.0], [0.0, -2.0]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 2.0]])
    D = np.array([[3.0]])
    if not lpv:
        return A, B, C, D
    # A 的系数在中点过零，结构取全部节点的并集。
    return np.stack([-A, A]), np.stack([B, B]), np.stack([C, 2 * C]), np.stack([D, D])


def lpv_config(**options):
    A, B, C, D = matrices(True)
    return LPVStateSpaceConfig(
        grids=(np.array([-1.0, 1.0]),), A=A, B=B, C=C, D=D, **options
    )


def source(*, sparse=False, lpv=False, cfg=None):
    @fr.system
    def System():
        u = fr.input("u", (1,))
        if lpv:
            plant = LPVStateSpace("plant", cfg or lpv_config(sparse=sparse))
            rho = fr.input("rho", (1,))
            rho >> plant.rho
        else:
            A, B, C, D = matrices()
            fixed = cfg or StateSpaceConfig(
                A=A.tolist(), B=B.tolist(), C=C.tolist(), D=D.tolist(), sparse=sparse
            )
            plant = StateSpace("plant", fixed)
        u >> plant.u
        fr.export(y=plant.y)

    return System.build("Root")


@pytest.mark.parametrize("target", [targets.numpy, targets.casadi, targets.jax])
@pytest.mark.parametrize("sparse", [False, True])
@pytest.mark.parametrize("lpv", [False, True])
def test_matrix_values(tmp_path, target, sparse, lpv):
    compiler_settings = ModelSettings()
    compiler_context = OperationContext(store=tmp_path)
    model_program = compilation.prepare(
        source(sparse=sparse, lpv=lpv),
        settings=compiler_settings,
        context=compiler_context,
    )
    model_target = compilation.compile(
        model_program, target=target, context=compiler_context
    )
    model = runtime.bind(model_target)
    x = model.x.build({"Root.plant::x": [0.3, -0.4]})
    inputs = {"Root::u": [0.7]}
    if lpv:
        inputs["Root::rho"] = [0.2]
    result = model.continuous_fn(
        0.0, x, model.xd.build(), model.u.build(inputs), model.p.build()
    )
    A, B, C, D = matrices(lpv)
    if lpv:
        A, B, C, D = tuple(0.4 * array[0] + 0.6 * array[1] for array in (A, B, C, D))
    np.testing.assert_allclose(
        model.to_numpy(result.xdot).ravel(), A @ [0.3, -0.4] + B @ [0.7], atol=1e-12
    )
    np.testing.assert_allclose(
        model.to_numpy(result.y).ravel(), C @ [0.3, -0.4] + D @ [0.7], atol=1e-12
    )
    assert model.p.total_size == 0
    np.testing.assert_array_equal(model.to_numpy(model.x.build()).ravel(), [0.0, 0.0])
    # 真实第二次声明/编译命中同一产物，响应仍然一致。
    warm_program = compilation.prepare(
        source(sparse=sparse, lpv=lpv),
        settings=compiler_settings,
        context=compiler_context,
    )
    warm_target = compilation.compile(
        warm_program, target=target, context=compiler_context
    )
    warm = runtime.bind(warm_target)
    assert warm.artifact is not None and warm.artifact.cache_hit
    repeat = warm.continuous_fn(
        0.0, x, warm.xd.build(), warm.u.build(inputs), warm.p.build()
    )
    np.testing.assert_allclose(
        warm.to_numpy(repeat.y), model.to_numpy(result.y), atol=1e-12
    )
    bundle = tmp_path / "bundle"
    artifacts.save(model.target_program, output_dir=bundle)
    restored = runtime.bind(bundle)
    recovered = restored.continuous_fn(
        0.0,
        restored.x.build({"Root.plant::x": [0.3, -0.4]}),
        restored.xd.build(),
        restored.u.build(inputs),
        restored.p.build(),
    )
    np.testing.assert_allclose(
        restored.to_numpy(recovered.y), model.to_numpy(result.y), atol=1e-12
    )


@pytest.mark.parametrize("boundary,expected", [("extrapolate", 1.25), ("clamp", 1.0)])
def test_boundary_and_external_ports(tmp_path, boundary, expected):
    cfg = lpv_config(boundary=boundary, state_name="perturbation")
    compiler_settings = ModelSettings()
    compiler_context = OperationContext(store=tmp_path)
    model_program = compilation.prepare(
        source(lpv=True, cfg=cfg), settings=compiler_settings, context=compiler_context
    )
    model_target = compilation.compile(
        model_program, target=targets.numpy, context=compiler_context
    )
    model = runtime.bind(model_target)
    result = model.continuous_fn(
        0.0,
        model.x.build({"Root.plant::perturbation": [0.0, 1.0]}),
        model.xd.build(),
        model.u.build({"Root::u": [0.0], "Root::rho": [1.25]}),
        model.p.build(),
    )
    np.testing.assert_allclose(result.xdot, [expected, -2 * expected])
    assert model.p.total_size == 0
    assert model.x.keys == ["Root.plant::perturbation"]
    assert set(model.u.keys) == {"Root::u", "Root::rho"}


def test_fixed_config_validation_and_roundtrip():
    A, B, C, D = matrices()
    cfg = StateSpaceConfig(
        A=A.tolist(), B=B.tolist(), C=C.tolist(), D=D.tolist(), sparse=True
    )
    assert (cfg.xdim, cfg.udim, cfg.ydim) == (2, 1, 1)
    assert StateSpaceConfig.model_validate_json(cfg.model_dump_json()) == cfg
    with pytest.raises(ValidationError, match="xdim conflicts"):
        StateSpaceConfig(xdim=1, A=A.tolist(), B=B.tolist(), C=C.tolist(), D=D.tolist())
    with pytest.raises(ValidationError, match="dimensions disagree"):
        StateSpaceConfig(A=A.tolist(), B=B.tolist(), C=[[1.0, 2.0, 3.0]], D=D.tolist())
    with pytest.raises(ValidationError, match="finite"):
        StateSpaceConfig(
            A=(A * np.nan).tolist(), B=B.tolist(), C=C.tolist(), D=D.tolist()
        )
    with pytest.raises(ValidationError, match="supplied together"):
        StateSpaceConfig(A=A.tolist())
    with pytest.raises(ValidationError, match="runtime parameters"):
        StateSpaceConfig(sparse=True)


def test_param_contract_and_new_nonzero_entries(tmp_path):
    @fr.system
    def System():
        u = fr.input("u", (1,))
        plant = StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))
        u >> plant.u
        fr.export(y=plant.y)

    model_program = compilation.prepare(
        System.build("Root"),
        context=OperationContext(store=tmp_path),
    )
    model_target = compilation.compile(
        model_program, target=targets.numpy, context=OperationContext(store=tmp_path)
    )
    model = runtime.bind(model_target)
    assert set(model.p.keys) == {f"Root.plant::{name}" for name in "ABCD"}
    x = model.x.build({"Root.plant::x": [1.0, 2.0]})
    u = model.u.build({"Root::u": [0.5]})
    default = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.build())
    np.testing.assert_allclose(default.xdot, [0.0, 0.0])
    np.testing.assert_allclose(default.y, [1.0])
    changed = model.continuous_fn(
        0.0,
        x,
        model.xd.build(),
        u,
        model.p.build(
            {
                "Root.plant::A": [[1.0, 3.0], [4.0, 5.0]],
                "Root.plant::B": [[2.0], [1.0]],
                "Root.plant::C": [[2.0, 1.0]],
                "Root.plant::D": [[6.0]],
            }
        ),
    )
    np.testing.assert_allclose(changed.xdot, [8.0, 14.5])
    np.testing.assert_allclose(changed.y, [7.0])


def test_removed_unified_interfaces():
    assert not {
        "StateSpaceData",
        "StateSpaceSchedule",
        "StateSpaceScheduling",
        "StateSpaceZOH",
    } & set(continous.__all__)
    assert list(inspect.signature(StateSpace).parameters) == ["instance_name", "cfg"]
    assert "method" not in StateSpaceConfig.model_fields
    assert "boundary" not in StateSpaceConfig.model_fields
    assert "sparse" not in inspect.signature(LPVStateSpace).parameters


@pytest.mark.parametrize("sparse", [False, True])
def test_external_rho_ad_and_archive(tmp_path, sparse):
    import casadi as ca
    import jax
    import jax.numpy as jnp

    compiler_settings = ModelSettings()
    compiler_context = OperationContext(store=tmp_path / "artifacts")
    ir = source(lpv=True, sparse=sparse)
    model_program = compilation.prepare(
        ir, settings=compiler_settings, context=compiler_context
    )
    model_target = compilation.compile(
        model_program, target=targets.casadi, context=compiler_context
    )
    model = runtime.bind(model_target)
    jax_model_program = compilation.prepare(
        ir, settings=compiler_settings, context=compiler_context
    )
    jax_model_target = compilation.compile(
        jax_model_program, target=targets.jax, context=compiler_context
    )
    jax_model = runtime.bind(jax_model_target)
    z = ca.MX.sym("z", 4)
    view = model.mx
    y = view.continuous_fn(
        0.0,
        z[:2],
        ca.MX.zeros(0),
        view.u.build({"Root::u": z[2:3], "Root::rho": z[3:4]}),
        view.p.build(),
    ).y
    function = ca.Function(
        "external_rho_ad", [z], [y, ca.jacobian(y, z), ca.hessian(y[0], z)[0]]
    )
    point = np.array([0.3, -0.4, 0.7, 0.2])
    expected = function(point)
    # y=(1.5+rho/2)*(x0+2*x1)+3*u 的独立解析 Hessian。
    hessian = np.zeros((4, 4))
    hessian[0, 3] = hessian[3, 0] = 0.5
    hessian[1, 3] = hessian[3, 1] = 1.0
    np.testing.assert_allclose(expected[2], hessian, atol=1e-12)

    def output(v):
        u = jax_model.u.build({"Root::u": v[2:3], "Root::rho": v[3:4]})
        return jax_model.continuous_fn(
            0.0, v[:2], jax_model.xd.build(), u, jax_model.p.build()
        ).y

    point_jax = jnp.asarray(point)
    direction = jnp.asarray([0.4, -0.2, 0.1, 0.3])
    np.testing.assert_allclose(
        output(point_jax), np.asarray(expected[0]).ravel(), atol=1e-12
    )
    np.testing.assert_allclose(
        jax.jvp(output, (point_jax,), (direction,))[1],
        np.asarray(expected[1] @ np.asarray(direction)).ravel(),
        atol=1e-12,
    )
    np.testing.assert_allclose(
        jax.jvp(jax.grad(lambda v: output(v)[0]), (point_jax,), (direction,))[1],
        hessian @ np.asarray(direction),
        atol=1e-12,
    )
    bundle = tmp_path / "bundle"
    artifacts.save(model.target_program, output_dir=bundle)
    restored = runtime.bind(bundle)
    result = restored.continuous_fn(
        0.0,
        restored.x.build({"Root.plant::x": point[:2]}),
        restored.xd.build(),
        restored.u.build({"Root::u": [point[2]], "Root::rho": [point[3]]}),
        restored.p.build(),
    )
    np.testing.assert_allclose(
        restored.to_numpy(result.y).ravel(), np.asarray(expected[0]).ravel(), atol=1e-12
    )


@pytest.mark.parametrize("sparse", [False, True])
@pytest.mark.parametrize("lpv", [False, True])
def test_native_matrix_blocks(tmp_path, sparse, lpv):
    compiler_settings = ModelSettings()
    compiler_context = OperationContext(store=tmp_path)
    model_program = compilation.prepare(
        source(lpv=lpv, sparse=sparse),
        settings=compiler_settings,
        context=compiler_context,
    )
    model_target = compilation.compile(
        model_program, target=targets.casadi, context=compiler_context
    )
    model = runtime.bind(model_target)
    native_target = compilation.compile(
        model.program, target=targets.NativeTarget(), context=compiler_context
    )
    native = runtime.bind(native_target)
    result = native.continuous_fn(
        0.0,
        native.x.build({"Root.plant::x": [0.3, -0.4]}),
        native.xd.build(),
        native.u.build(
            {"Root::u": [0.7], "Root::rho": [0.29]} if lpv else {"Root::u": [0.7]}
        ),
        native.p.build(),
    )
    np.testing.assert_allclose(
        native.to_numpy(result.y).ravel(), [1.2775 if lpv else 1.6], atol=1e-12
    )


@pytest.mark.parametrize("method", ["linear", "cubic"])
@pytest.mark.parametrize("sparse", [False, True])
@pytest.mark.parametrize("target", [targets.numpy, targets.casadi, targets.jax])
def test_lpv_multiaxis_nodes_and_extrapolation(tmp_path, method, sparse, target):
    grids = (np.array([0.0, 1.0, 2.0, 3.0]), np.array([0.0, 2.0, 4.0, 6.0]))
    q, r = np.meshgrid(*grids, indexing="ij")
    A = (q * r + 1)[..., None, None]
    B = (q - r)[..., None, None]
    C = (q + 2 * r + 2)[..., None, None]
    D = (q * r / 2)[..., None, None]

    @fr.system
    def System():
        u = fr.input("u", (1,))
        rho = fr.input("rho", (2,))
        plant = LPVStateSpace(
            "plant",
            LPVStateSpaceConfig(
                grids=grids, A=A, B=B, C=C, D=D, method=method, sparse=sparse
            ),
        )
        u >> plant.u
        rho >> plant.rho
        fr.export(y=plant.y)

    model_program = compilation.prepare(
        System.build("Root"),
        context=OperationContext(store=tmp_path),
    )
    model_target = compilation.compile(
        model_program, target=target, context=OperationContext(store=tmp_path)
    )
    model = runtime.bind(model_target)
    for q0, r0 in [(0.0, 0.0), (1.0, 2.0), (3.0, 6.0), (-0.2, 7.0), (0.4, 1.2)]:
        result = model.continuous_fn(
            0.0,
            model.x.build({"Root.plant::x": [0.3]}),
            model.xd.build(),
            model.u.build({"Root::u": [0.7], "Root::rho": [q0, r0]}),
            model.p.build(),
        )
        np.testing.assert_allclose(
            model.to_numpy(result.xdot).ravel(),
            [(q0 * r0 + 1) * 0.3 + (q0 - r0) * 0.7],
            atol=1e-11,
        )
        np.testing.assert_allclose(
            model.to_numpy(result.y).ravel(),
            [(q0 + 2 * r0 + 2) * 0.3 + q0 * r0 / 2 * 0.7],
            atol=1e-11,
        )


@pytest.mark.parametrize(
    "case", ["empty", "grid", "cubic", "shape", "finite", "complex"]
)
def test_lpv_rejects_invalid_config(case):
    A, B, C, D = matrices(True)
    grids = (np.array([-1.0, 1.0]),)
    method = "linear"
    if case == "empty":
        grids = ()
    elif case == "grid":
        grids = (np.array([1.0, -1.0]),)
    elif case == "cubic":
        method = "cubic"
    elif case == "shape":
        C = np.ones((2, 1, 3))
    elif case == "finite":
        A = A * np.nan
    elif case == "complex":
        A = A + 1j
    with pytest.raises(ValidationError):
        LPVStateSpaceConfig(grids=grids, A=A, B=B, C=C, D=D, method=method)


def test_lpv_config_retains_arrays_and_rejects_callback():
    A, B, C, D = matrices(True)
    grid = np.array([-1.0, 1.0])
    cfg = LPVStateSpaceConfig(grids=(grid,), A=A, B=B, C=C, D=D)
    assert cfg.grids[0] is grid
    assert cfg.A is A and cfg.B is B and cfg.C is C and cfg.D is D
    assert cfg.model_dump()["A"] is A
    assert list(inspect.signature(LPVStateSpace).parameters) == ["instance_name", "cfg"]
    assert "scheduling" not in LPVStateSpaceConfig.model_fields
    assert "lpv_state_space" not in continous.__all__
    with pytest.raises(ValidationError, match="Extra inputs"):
        LPVStateSpaceConfig.model_validate(
            {**cfg.model_dump(), "scheduling": lambda x: (x,)}
        )

    @fr.system
    def OldInterface():
        LPVStateSpace("plant", cfg, scheduling=lambda x: (x,))

    with pytest.raises(TypeError, match="scheduling"):
        OldInterface.build("Root")


@pytest.mark.parametrize("sparse", [False, True])
@pytest.mark.parametrize("target", [targets.numpy, targets.casadi, targets.jax])
def test_external_lpv_trajectory_and_endpoint_output(tmp_path, sparse, target):
    from scipy.integrate import solve_ivp

    h = 0.01
    compiler_settings = ModelSettings(dt=h, integrator="rk4")
    compiler_context = OperationContext(store=tmp_path)
    model_program = compilation.prepare(
        source(lpv=True, sparse=sparse),
        settings=compiler_settings,
        context=compiler_context,
    )
    model_target = compilation.compile(
        model_program, target=target, context=compiler_context
    )
    model = runtime.bind(model_target)
    initial = np.array([0.3, -0.4])

    reference = initial
    x = model.x.build({"Root.plant::x": initial})

    def rhs(t, state, rho):
        return np.array([rho * state[1], -2 * rho * state[1] + 0.7])

    for k in range(5):
        rho = 0.2 + 0.01 * k
        solution = solve_ivp(
            rhs,
            (k * h, (k + 1) * h),
            reference,
            args=(rho,),
            method="DOP853",
            rtol=1e-12,
            atol=1e-13,
        )
        reference = solution.y[:, -1]
        result = model.discrete_fn(
            k * h,
            x,
            model.xd.build(),
            model.u.build({"Root::u": [0.7], "Root::rho": [rho]}),
            model.p.build(),
        )
        x = result.x_next
        np.testing.assert_allclose(model.to_numpy(x).ravel(), reference, atol=1e-11)
        expected = (1.5 + 0.5 * rho) * (reference[0] + 2 * reference[1]) + 2.1
        np.testing.assert_allclose(
            model.to_numpy(result.y).ravel(), [expected], atol=1e-11
        )


def test_native_batch_lpv_and_archive(tmp_path):
    compiler_settings = ModelSettings(dt=0.01)
    compiler_context = OperationContext(store=tmp_path / "artifacts")
    model_program = compilation.prepare(
        source(lpv=True, sparse=True),
        settings=compiler_settings,
        context=compiler_context,
    )
    model_target = compilation.compile(
        model_program, target=targets.casadi, context=compiler_context
    )
    model = runtime.bind(model_target)
    batch_target = compilation.compile(
        model.program,
        target=targets.NativeBatchTarget(batch_size=2),
        context=compiler_context,
    )
    batch = runtime.bind(batch_target)
    x = batch.x.build({"Root.plant::x": [[0.3, -0.4], [0.1, 0.2]]})
    u = batch.u.build({"Root::u": [[0.7], [0.2]], "Root::rho": [[0.29], [0.5]]})
    result = batch.discrete_fn(0.0, x, batch.xd.build(), u, batch.p.build())
    for i, (point, control, rho) in enumerate(
        [([0.3, -0.4], 0.7, 0.29), ([0.1, 0.2], 0.2, 0.5)]
    ):
        ref = model.discrete_fn(
            0.0,
            model.x.build({"Root.plant::x": point}),
            model.xd.build(),
            model.u.build({"Root::u": [control], "Root::rho": [rho]}),
            model.p.build(),
        )
        np.testing.assert_allclose(
            result.x_next[i], model.to_numpy(ref.x_next).ravel(), atol=1e-12
        )
        np.testing.assert_allclose(
            result.y[i], model.to_numpy(ref.y).ravel(), atol=1e-12
        )
    bundle = tmp_path / "batch_bundle"
    artifacts.save(batch.target_program, output_dir=bundle)
    restored = runtime.bind(bundle)
    again = restored.discrete_fn(0.0, x, restored.xd.build(), u, restored.p.build())
    np.testing.assert_allclose(again.x_next, result.x_next, atol=1e-12)
    np.testing.assert_allclose(again.y, result.y, atol=1e-12)

"""离散 SS/LPV 的更新、旧状态输出、步初采样、AD 和归档契约。"""

import inspect

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_std.blocks import continous as ct
from fly_ruler_std.blocks import discrete as dt


@pytest.fixture(scope="module", autouse=True)
def jax_double_precision():
    import jax

    with jax.enable_x64():
        yield


def config(lpv, sparse):
    A = np.array([[0.9, 0.1], [0.0, 0.8]])
    B = np.array([[0.0], [0.1]])
    C = np.array([[1.0, 2.0]])
    D = np.array([[3.0]])
    if lpv:
        return dt.LPVStateSpaceConfig(
            grids=(np.array([0.0, 2.0]),),
            A=np.stack([A, 2 * A]),
            B=np.stack([B, B]),
            C=np.stack([C, 2 * C]),
            D=np.stack([D, D]),
            sparse=sparse,
        )
    return dt.StateSpaceConfig(
        A=A.tolist(), B=B.tolist(), C=C.tolist(), D=D.tolist(), sparse=sparse
    )


def source(lpv=False, sparse=False):
    cfg = config(lpv, sparse)

    @fr.system
    def System():
        u = fr.input("u", (1,))
        plant = dt.LPVStateSpace("plant", cfg) if lpv else dt.StateSpace("plant", cfg)
        u >> plant.u
        if lpv:
            rho = fr.input("rho", (1,))
            rho >> plant.rho
        fr.export(y=plant.y)

    return System.build("Root")


@pytest.mark.parametrize("lpv", [False, True])
@pytest.mark.parametrize("sparse", [False, True])
@pytest.mark.parametrize(
    "target", [fr.targets.numpy, fr.targets.casadi, fr.targets.jax]
)
def test_discrete_maps_and_persistence(tmp_path, lpv, sparse, target):
    compiler = fr.Compiler(
        fr.CompilerSpec(
            artifact_dir=tmp_path / "artifacts",
            cache_policy="reuse",
            dt=0.2,
            integrator="rk4",
        )
    )
    model = compiler.compile(source(lpv, sparse), target=target)
    assert (
        model.x.total_size == 0 and model.xd.total_size == 2 and model.p.total_size == 0
    )
    np.testing.assert_array_equal(model.to_numpy(model.xd.build()).ravel(), [0.0, 0.0])
    point = np.array([0.3, -0.4])
    inputs = {"Root::u": [0.7], **({"Root::rho": [0.4]} if lpv else {})}
    xd = model.xd.build({"Root.plant::x": point})
    u = model.u.build(inputs)
    held = model.continuous_fn(0.0, model.x.build(), xd, u, model.p.build())
    step = model.discrete_fn(0.0, model.x.build(), xd, u, model.p.build())
    factor = 1.2 if lpv else 1.0
    expected = factor * np.array([[0.9, 0.1], [0.0, 0.8]]) @ point + np.array(
        [0.0, 0.07]
    )
    expected_y = factor * np.array([[1.0, 2.0]]) @ point + 2.1
    np.testing.assert_allclose(model.to_numpy(held.y).ravel(), expected_y, atol=1e-12)
    np.testing.assert_allclose(model.to_numpy(step.y).ravel(), expected_y, atol=1e-12)
    np.testing.assert_allclose(
        model.to_numpy(step.xd_next).ravel(), expected, atol=1e-12
    )
    np.testing.assert_allclose(model.to_numpy(xd).ravel(), point, atol=1e-12)
    second = model.discrete_fn(0.2, model.x.build(), step.xd_next, u, model.p.build())
    np.testing.assert_allclose(
        model.to_numpy(second.y).ravel(),
        factor * np.array([[1.0, 2.0]]) @ expected + 2.1,
        atol=1e-12,
    )
    warm = compiler.compile(source(lpv, sparse), target=target)
    assert warm.artifact is not None and warm.artifact.cache_hit
    bundle = tmp_path / "bundle"
    compiler.save(model, output_dir=bundle)
    restored = compiler.load(bundle, target=target)
    repeated = restored.discrete_fn(
        0.0, restored.x.build(), xd, restored.u.build(inputs), restored.p.build()
    )
    np.testing.assert_allclose(
        restored.to_numpy(repeated.xd_next).ravel(), expected, atol=1e-12
    )


def test_discrete_param_contract_and_dt_does_not_rescale(tmp_path):
    @fr.system
    def System():
        u = fr.input("u", (1,))
        block = dt.StateSpace("plant", dt.StateSpace.Config(xdim=2))
        u >> block.u
        fr.export(y=block.y)

    for h in [0.01, 0.2]:
        model = fr.Compiler(
            fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="reuse", dt=h)
        ).compile(System.build("Root"), target=fr.targets.numpy)
        assert set(model.p.keys) == {f"Root.plant::{name}" for name in "ABCD"}
        result = model.discrete_fn(
            0.0,
            model.x.build(),
            model.xd.build({"Root.plant::x": [1.0, 2.0]}),
            model.u.build({"Root::u": [0.5]}),
            model.p.build(
                {
                    "Root.plant::A": [[1.0, 3.0], [4.0, 5.0]],
                    "Root.plant::B": [[2.0], [1.0]],
                    "Root.plant::C": [[2.0, 1.0]],
                    "Root.plant::D": [[6.0]],
                }
            ),
        )
        np.testing.assert_allclose(result.xd_next, [8.0, 14.5])
        np.testing.assert_allclose(result.y, [7.0])


def test_discrete_lpv_step_start_and_mixed_state_names(tmp_path):
    cfg = config(True, True)

    @fr.block
    def Ramp():
        q = fr.state("q", (1,), default=[0.2])
        fr.output("rho", q)
        fr.dynamics({q: fr.math.vector([1.0])})

    @fr.system
    def System():
        u = fr.input("u", (1,))
        ramp = Ramp("ramp")
        continuous = ct.StateSpace("continuous", ct.StateSpace.Config())
        plant = dt.LPVStateSpace("plant", cfg)
        plain = dt.StateSpace("plain", dt.StateSpace.Config())
        ramp.rho >> plant.rho
        u >> plant.u
        u >> plain.u
        u >> continuous.u
        fr.export(y=plant.y, plain=plain.y, continuous=continuous.y)

    model = fr.Compiler(
        fr.CompilerSpec(
            artifact_dir=tmp_path, cache_policy="reuse", dt=1.0, integrator="rk4"
        )
    ).compile(System.build("Root"), target=fr.targets.numpy)
    result = model.discrete_fn(
        0.0,
        model.x.build(),
        model.xd.build({"Root.plant::x": [0.3, -0.4]}),
        model.u.build({"Root::u": [0.7]}),
        model.p.build(),
    )
    actual = model.xd.read(result.xd_next, by="path")["Root.plant::x"]
    # 步初 rho=.2 冻结更新候选；积分末 rho=1.2，但离散输出仍读旧 xd。
    np.testing.assert_allclose(
        actual,
        1.1 * np.array([[0.9, 0.1], [0.0, 0.8]]) @ np.array([0.3, -0.4]) + [0.0, 0.07],
    )
    np.testing.assert_allclose(
        model.y.read(result.y, by="path")["Root::y"], [1.6 * (-0.5) + 2.1]
    )
    assert set(model.xd.keys) == {"Root.plant::x", "Root.plain::x"}
    assert "Root.continuous::x" in model.x.keys


@pytest.mark.parametrize("lpv", [False, True])
@pytest.mark.parametrize("sparse", [False, True])
def test_discrete_native_batch(tmp_path, lpv, sparse):
    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path / "artifacts", cache_policy="reuse")
    )
    model = compiler.compile(source(lpv, sparse), target=fr.targets.casadi)
    batch = compiler.convert(model, target=fr.targets.NativeBatchTarget(batch_size=2))
    xd = batch.xd.build({"Root.plant::x": [[0.3, -0.4], [0.1, 0.2]]})
    values = {
        "Root::u": [[0.7], [0.2]],
        **({"Root::rho": [[0.4], [1.0]]} if lpv else {}),
    }
    result = batch.discrete_fn(
        0.0, batch.x.build(), xd, batch.u.build(values), batch.p.build()
    )
    for i in range(2):
        ref = model.discrete_fn(
            0.0,
            model.x.build(),
            model.xd.build({"Root.plant::x": xd[i]}),
            model.u.build({key: value[i] for key, value in values.items()}),
            model.p.build(),
        )
        np.testing.assert_allclose(
            result.xd_next[i], model.to_numpy(ref.xd_next).ravel(), atol=1e-12
        )
        np.testing.assert_allclose(
            result.y[i], model.to_numpy(ref.y).ravel(), atol=1e-12
        )
    compiler.save(batch, output_dir=tmp_path / "bundle")
    loaded = compiler.load(
        tmp_path / "bundle", target=fr.targets.NativeBatchTarget(batch_size=2)
    )
    repeat = loaded.discrete_fn(
        0.0, loaded.x.build(), xd, loaded.u.build(values), loaded.p.build()
    )
    np.testing.assert_allclose(repeat.xd_next, result.xd_next, atol=1e-12)


def test_discrete_lpv_ad(tmp_path):
    import casadi as ca
    import jax
    import jax.numpy as jnp

    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="reuse"))
    ir = source(True, True)
    model = compiler.compile(ir, target=fr.targets.casadi)
    jm = compiler.compile(ir, target=fr.targets.jax)
    z = ca.MX.sym("z", 4)
    v = model.mx
    result = v.discrete_fn(
        0.0,
        ca.MX.zeros(0),
        z[:2],
        v.u.build({"Root::u": z[2:3], "Root::rho": z[3:4]}),
        v.p.build(),
    )
    out = ca.vertcat(result.xd_next, result.y)
    f = ca.Function(
        "discrete_ad", [z], [out, ca.jacobian(out, z), ca.hessian(ca.sum1(out), z)[0]]
    )
    point = jnp.array([0.3, -0.4, 0.7, 0.4])

    def output(a):
        step = jm.discrete_fn(
            0.0,
            jm.x.build(),
            a[:2],
            jm.u.build({"Root::u": a[2:3], "Root::rho": a[3:4]}),
            jm.p.build(),
        )
        return jnp.concatenate([step.xd_next, step.y])

    expected = f(np.asarray(point))
    np.testing.assert_allclose(
        output(point), np.asarray(expected[0]).ravel(), atol=1e-12
    )
    np.testing.assert_allclose(jax.jacfwd(output)(point), expected[1], atol=1e-12)
    np.testing.assert_allclose(
        jax.hessian(lambda a: jnp.sum(output(a)))(point), expected[2], atol=1e-12
    )


def test_discrete_cfg_only_interfaces():
    for block in [dt.StateSpace, dt.LPVStateSpace]:
        assert list(inspect.signature(block).parameters) == ["instance_name", "cfg"]
    assert dt.StateSpace.Config is ct.StateSpace.Config
    assert dt.LPVStateSpace.Config is ct.LPVStateSpace.Config

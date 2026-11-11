"""共享准备按网格和坐标引用划界，RK4 不复用变化后的坐标。"""

import ast
import re

import casadi as ca
import fly_ruler_core as core
import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, runtime, targets


def test_shared_axes_distinguish_coordinates_and_geometry(tmp_path):
    grids = [
        np.array([-0.8, -0.2, 0.3, 0.7, 1.4]),
        np.array([-0.9, -0.4, 0.1, 0.6, 1.3]),
    ]
    changed = [grids[0] + 0.11, grids[1]]
    x, y = np.meshgrid(*grids, indexing="ij")
    xx, yy = np.meshgrid(*changed, indexing="ij")

    @fr.block
    def Lookup():
        q = fr.input("q", 2)
        first = fr.resource.interpolator(
            "first", grids, x**3 + x * x * y, method="cubic"
        )
        second = fr.resource.interpolator(
            "second", grids, x * y * y + y**3, method="cubic"
        )
        third = fr.resource.interpolator("third", changed, xx * yy, method="cubic")
        value = (
            first(q[0], q[1]) * second(q[0], q[1])
            + second(q[0] + 0.17, q[1])
            + third(q[0], q[1])
        )
        fr.output("value", value)

    @fr.system
    def System():
        q = fr.input("q", 2)
        lookup = Lookup("lookup")
        q >> lookup.q
        fr.export(
            value=lookup.value, gain=fr.jacobian(output=lookup.value, wrt=lookup.q)
        )

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            context=core.OperationContext(store=tmp_path),
        )
    )
    source = model.artifact.file(artifacts.ArtifactFile.BACKEND_SOURCE).read_text()
    tree = ast.parse(source)
    block = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_trace_block_Root_lookup__phase2"
    )
    prepares = [
        node
        for node in ast.walk(block)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id.startswith("_cubic_axis_")
            for target in node.targets
        )
    ]
    assert len(prepares) == 4
    assert len(set(re.findall(r'"(axis_[0-9a-f]+)":', source))) == 3
    q = ca.SX.sym("q", 2)
    a, b = q[0], q[1]
    expected = (
        (a**3 + a * a * b) * (a * b * b + b**3) + (a + 0.17) * b * b + b**3 + a * b
    )
    named = model.sx.y.read(model.sx.continuous_fn(0, [], [], q, []).y, by="path")
    value = named["Root::value"]
    gain = named["Root::gain"]
    check = ca.Function("shared_check", [q], [value, gain, ca.jacobian(gain, q)])
    reference = ca.Function(
        "reference",
        [q],
        [expected, ca.jacobian(expected, q), ca.hessian(expected, q)[0]],
    )
    for point in [[0.31, 0.41], [-1.1, 1.5], [0.7, 0.1], [0.9, -0.3], [0.31, 0.41]]:
        for actual, wanted in zip(check(point), reference(point), strict=True):
            np.testing.assert_allclose(actual, wanted, rtol=1e-10, atol=1e-9)


def test_shared_geometry_rk4_recomputes_each_stage(tmp_path):
    nodes = np.array([-1.0, -0.5, 0.1, 0.3, 1.2, 2.0])

    @fr.block
    def Lookup():
        q = fr.input("q", 1)
        first = fr.resource.interpolator("first", [nodes], nodes**2 + 1, method="cubic")
        second = fr.resource.interpolator(
            "second", [nodes], nodes**3 - nodes, method="cubic"
        )
        fr.output("value", 0.1 + first(q[0]) + 0.01 * second(q[0]))

    @fr.block
    def State():
        state = fr.state("state", 1, default=[0.28])
        rhs = fr.input("rhs", 1)
        fr.dynamics({state: rhs})
        fr.output("value", state)

    @fr.system
    def System():
        state = State("state")
        lookup = Lookup("lookup")
        state.value >> lookup.q
        lookup.value >> state.rhs
        fr.export(value=lookup.value)

    dt = 0.02
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"),
                settings=core.ModelSettings(dt=dt, integrator="rk4"),
                context=core.OperationContext(store=tmp_path),
            ),
            context=core.OperationContext(store=tmp_path),
        )
    )

    def rhs(z):
        return 0.1 + z * z + 1 + 0.01 * (z**3 - z)

    def rk4(z):
        a = rhs(z)
        b = rhs(z + dt * a / 2)
        c = rhs(z + dt * b / 2)
        d = rhs(z + dt * c)
        return z + dt * (a + 2 * b + 2 * c + d) / 6

    z = ca.SX.sym("z")
    result = model.sx.discrete_fn(0, z, [], [], []).x_next
    check = ca.Function("rk4_map", [z], [result, ca.jacobian(result, z)])
    reference = ca.Function("rk4_reference", [z], [rk4(z), ca.jacobian(rk4(z), z)])
    for point in [0.28, 0.285, 0.31, 0.9, -0.7, 0.28]:
        for actual, wanted in zip(check(point), reference(point), strict=True):
            np.testing.assert_allclose(actual, wanted, rtol=1e-11, atol=1e-11)
    assert float(check(0.28)[0]) > 0.3


def test_jax_geometry_buffers_share_constant_identity(tmp_path):
    import jax
    import jax.numpy as jnp

    grids = [
        np.array([-0.8, -0.2, 0.3, 0.7, 1.4]),
        np.array([-0.9, -0.4, 0.1, 0.6, 1.3]),
    ]
    x, y = np.meshgrid(*grids, indexing="ij")

    @fr.block
    def Lookup():
        q = fr.input("q", 2)
        first = fr.resource.interpolator(
            "first", grids, x**3 + x * x * y, method="cubic"
        )
        second = fr.resource.interpolator(
            "second", grids, x * y * y + y**3, method="cubic"
        )
        fr.output("value", first(q[0], q[1]) + second(q[0], q[1]))

    @fr.system
    def System():
        q = fr.input("q", 2)
        lookup = Lookup("lookup")
        q >> lookup.q
        fr.export(value=lookup.value)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            target=targets.jax,
            context=core.OperationContext(store=tmp_path),
        )
    )

    def evaluate(q):
        e = jnp.zeros(0)
        return model.continuous_fn(0, e, e, q, e).y

    closed = jax.make_jaxpr(evaluate)(jnp.array([0.31, 0.41]))
    # Two coefficient tensors plus two geometry pairs; formerly 10 constants.
    assert len(closed.consts) == 6

    def analytic(q):
        x, y = q
        return jnp.array([x**3 + x * x * y + x * y * y + y**3])

    points = jnp.array([[0.31, 0.41], [-1.1, 1.5], [0.7, 0.1]])
    actual = jax.jit(
        jax.vmap(
            lambda q: (
                evaluate(q),
                jax.jacfwd(evaluate)(q),
                jax.jacfwd(jax.jacfwd(evaluate))(q),
            )
        )
    )(points)
    expected = jax.vmap(
        lambda q: (
            analytic(q),
            jax.jacfwd(analytic)(q),
            jax.jacfwd(jax.jacfwd(analytic))(q),
        )
    )(points)
    for a, b in zip(actual, expected, strict=True):
        np.testing.assert_allclose(a, b, rtol=1e-10, atol=1e-9)

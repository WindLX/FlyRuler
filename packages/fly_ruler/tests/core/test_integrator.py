"""显式积分方法的构造、名称解析、生成数值与缓存行为。"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, compiler, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core.integrator._catalog import (
    _available_methods,
    _build_index,
    _get_tableau,
)
from fly_ruler_core.integrator._tableau import _ButcherTableau


@pytest.fixture
def midpoint() -> _ButcherTableau:
    return _ButcherTableau(
        id="midpoint",
        name="Midpoint",
        order=2,
        c=(0.0, 0.5),
        a=((), (0.5,)),
        b=(0.0, 1.0),
        aliases=("explicit_midpoint",),
    )


@pytest.mark.parametrize("name", _available_methods())
def test_all_names_resolve_to_one_definition(name: str) -> None:
    method = _get_tableau(name)
    assert method is not None
    for spelling in (method.id, method.name, *method.aliases):
        assert _get_tableau(spelling) is method
        assert _get_tableau(spelling.upper()) is method
    assert method.stages == len(method.a) == len(method.b)


@pytest.mark.parametrize(
    ("alias", "canonical"),
    [
        ("ode1", "euler"),
        ("ode2", "heun"),
        ("ode3", "bogacki-shampine"),
        ("bogacki_shampine", "bogacki-shampine"),
        ("ode4", "rk4"),
        ("ode5", "dormand-prince_5"),
        ("dopri5", "dormand-prince_5"),
        ("dormand_prince5", "dormand-prince_5"),
        ("Dormand-Prince 5", "dormand-prince_5"),
        ("ode8", "dormand-prince_8"),
        ("dop853", "dormand-prince_8"),
        ("dormand_prince8", "dormand-prince_8"),
        ("Dormand-Prince 8", "dormand-prince_8"),
    ],
)
def test_existing_method_spellings_keep_their_meaning(alias, canonical) -> None:
    method = _get_tableau(alias)
    assert method is not None
    assert method.id == canonical


def test_unknown_method_does_not_register_constructed_objects(midpoint) -> None:
    assert _get_tableau("not-a-method") is None
    assert _get_tableau(midpoint.aliases[0]) is None


def test_sparse_weights_are_derived_and_definition_is_frozen(midpoint) -> None:
    assert midpoint.active_weights == ((), ((0, 0.5),))
    assert midpoint.active_b == ((1, 1.0),)
    with pytest.raises(FrozenInstanceError):
        midpoint.b = (0.5, 0.5)
    changed = replace(midpoint, c=(0.0, 1.0), a=((), (1.0,)), b=(0.5, 0.5))
    assert changed.active_weights == ((), ((0, 1.0),))
    assert changed.active_b == ((0, 0.5), (1, 0.5))
    assert midpoint.active_b == ((1, 1.0),)


@pytest.mark.parametrize(
    ("changes", "error", "message"),
    [
        ({"id": "Midpoint"}, ValueError, "lowercase"),
        ({"name": " "}, ValueError, "empty"),
        ({"aliases": ("same", "SAME")}, ValueError, "unique"),
        ({"aliases": (1,)}, TypeError, "strings"),
        ({"aliases": ["other"]}, TypeError, "tuple"),
        ({"order": 0}, ValueError, "positive integer"),
        ({"order": True}, TypeError, "positive integer"),
        ({"order": 2.0}, TypeError, "positive integer"),
        ({"c": (), "a": (), "b": ()}, ValueError, "nonzero length"),
        ({"b": (1.0,)}, ValueError, "same nonzero length"),
        ({"a": ((),)}, ValueError, "same nonzero length"),
        ({"a": ((0.0,), (0.5,))}, ValueError, "row 0"),
        ({"a": ((), (0.5, 0.0))}, ValueError, "row 1"),
        ({"a": ((), [0.5])}, TypeError, "rows must use tuples"),
        ({"c": [0.0, 0.5]}, TypeError, "must use tuples"),
        ({"c": (False, 0.5)}, TypeError, "real numbers"),
        ({"a": ((), ("0.5",))}, TypeError, "real numbers"),
        ({"c": (0.0, np.inf)}, ValueError, "finite"),
        ({"a": ((), (np.nan,))}, ValueError, "finite"),
        ({"b": (0.0, np.inf)}, ValueError, "finite"),
        ({"c": (0.0, 0.25)}, ValueError, "sum to c"),
        ({"b": (0.0, 0.5)}, ValueError, "sum to one"),
    ],
)
def test_invalid_definitions_fail_at_construction(midpoint, changes, error, message):
    with pytest.raises(error, match=message):
        replace(midpoint, **changes)


def test_catalog_rejects_cross_method_name_collisions(midpoint) -> None:
    other = replace(midpoint, id="other", name="Other", aliases=("MIDPOINT",))
    with pytest.raises(ValueError, match="collision"):
        _build_index((midpoint, other))
    index = _build_index((midpoint,))
    with pytest.raises(TypeError):
        index["new"] = midpoint


@fr.block
def _NonAutonomousPlant() -> None:
    x = fr.state("x", 1, default=[1.0])
    fr.dynamics({x: -2.0 * x + fr.time()})
    fr.output("y", x)


@fr.system
def _NonAutonomousSystem() -> None:
    plant = _NonAutonomousPlant("plant")
    fr.export(y=plant.y)


@pytest.mark.parametrize(
    "backend",
    [
        pytest.param(targets.numpy, id="numpy"),
        pytest.param(
            targets.casadi,
            id="casadi",
            marks=pytest.mark.skipif(
                importlib.util.find_spec("casadi") is None,
                reason="CasADi backend is not installed",
            ),
        ),
        pytest.param(
            targets.jax,
            id="jax",
            marks=pytest.mark.skipif(
                importlib.util.find_spec("jax") is None,
                reason="JAX backend is not installed",
            ),
        ),
    ],
)
@pytest.mark.parametrize("method", _available_methods())
def test_generated_methods_converge_and_discrete_uses_one_flow_step(backend, method):
    """用非自治解析解检验系数和级时间，不复制 RK 实现。"""
    tableau = _get_tableau(method)
    assert tableau is not None
    model = runtime.bind(
        compiler.compile(
            compiler.prepare(
                _NonAutonomousSystem.build("Integrator"),
                settings=ModelSettings(integrator=method, dt=0.5),
            ),
            target=backend,
        )
    )
    x0, xd, u, p = (
        np.array([1.0]),
        model.xd.build(),
        model.u.build(),
        model.p.default(),
    )
    first = model.flow_fn(0.0, x0, xd, u, p, 0.5)
    discrete, _, _, _ = model.discrete_fn(0.0, x0, xd, u, p)
    np.testing.assert_allclose(discrete, first, rtol=1e-13, atol=1e-13)
    np.testing.assert_array_equal(
        np.asarray(model.flow_fn(0.0, x0, xd, u, p, 0.0)).reshape(-1), x0
    )
    errors = []
    for h in (0.25, 0.125):
        exact = 1.25 * np.exp(-2.0 * h) + h / 2.0 - 0.25
        x = model.flow_fn(0.0, x0, xd, u, p, h)
        errors.append(abs(float(np.asarray(x).reshape(-1)[0]) - exact))
    # p 阶主公式的单步局部误差为 O(h**(p+1))。
    assert errors[1] < errors[0] / 2 ** (tableau.order + 0.5), (method, errors)


def test_unknown_method_reports_available_choices() -> None:
    program = compiler.prepare(
        _NonAutonomousSystem.build("InvalidIntegrator"),
        settings=ModelSettings(integrator="not-a-method"),
    )
    with pytest.raises(ValueError, match="Unknown integrator.*Available:.*rk4"):
        compiler.compile(program, target=targets.numpy)


def test_method_implementation_change_invalidates_generated_cache(
    tmp_path: Path,
) -> None:
    """独立进程修改候选副本；不更改仓库源码或进程内全局方法目录。"""
    import fly_ruler_core

    copied = tmp_path / "python" / "fly_ruler_core"
    shutil.copytree(
        Path(fly_ruler_core.__file__).parent,
        copied,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    script = r"""
import json
import sys
import numpy as np
from fly_ruler_core import (
    ModelSettings,
    OperationContext,
    artifacts,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr


@fr.block
def Plant():
    x = fr.state("x", 1, default=[1.0])
    fr.dynamics({x: x * x + fr.time()})
    fr.output("y", x)


@fr.system
def System():
    plant = Plant("plant")
    fr.export(y=plant.y)


def step(target):
    model = runtime.bind(target)
    result = model.discrete_fn(
        0.0, np.array([1.0]), model.xd.build(), model.u.build(), model.p.default()
    )
    return float(np.asarray(result[0]).reshape(-1)[0])


program = compiler.prepare(
    System.build("CacheIntegrator"),
    settings=ModelSettings(integrator="midpoint", dt=0.1),
)
target = compiler.compile(
    program,
    target=targets.numpy,
    context=OperationContext(store="store", cache=sys.argv[1]),
)
if sys.argv[2] == "save":
    artifacts.save(target, output_dir="saved")
old = artifacts.read_target("saved")
print(
    json.dumps(
        {"key": target.artifact.key, "value": step(target), "saved_value": step(old)}
    )
)
"""
    env = dict(os.environ, PYTHONPATH=str(copied.parent))

    def run(cache: str, action: str) -> dict[str, object]:
        result = subprocess.run(
            [sys.executable, "-c", script, cache, action],
            cwd=tmp_path,
            env=env,
            check=False,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout.splitlines()[-1])

    original = run("reuse", "save")
    assert run("readonly", "read") == original
    catalog = copied / "integrator" / "_catalog.py"
    source = catalog.read_text()
    # 用 Heun 的合法二阶公式替换副本里的 Midpoint，名称和模型设置保持不变。
    start = source.index('id="midpoint"')
    end = source.index('id="heun"', start)
    method_source = source[start:end]
    method_source = method_source.replace("c=(0.0, 0.5)", "c=(0.0, 1.0)")
    method_source = method_source.replace("a=((), (0.5,))", "a=((), (1.0,))")
    method_source = method_source.replace("b=(0.0, 1.0)", "b=(0.5, 0.5)")
    catalog.write_text(source[:start] + method_source + source[end:])
    # 避免同秒、同大小的 Python 字节码缓存掩盖候选源码变化。
    shutil.rmtree(copied / "integrator" / "__pycache__")
    changed = run("reuse", "read")
    assert changed["key"] != original["key"]
    assert original["value"] == pytest.approx(1.11525, abs=1e-14)
    assert changed["value"] == pytest.approx(1.1155, abs=1e-14)
    assert changed["saved_value"] == original["saved_value"]

"""模型准备的数学资源、身份、缓存与独立恢复。"""

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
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
def _Plant():
    q = fr.input("q", 1)
    x = fr.state("x", 1, default=[1.0])
    table = fr.resource.interpolator(
        "table",
        [[-2.0, -0.2, 0.3, 2.0]],
        np.square([-2.0, -0.2, 0.3, 2.0]),
        method="cubic",
        extrapolation="linear",
    )
    fr.dynamics({x: -x})
    fr.output("table", table(q))
    fr.output("state", x)


@fr.system
def _System():
    q = fr.input("q", 1)
    p = _Plant("plant")
    q >> p.q
    fr.export(table=p.table, state=p.state)


_BLOCK_MATH = """
import importlib.abc
import sys
class NoPreparation(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if (fullname == "scipy" or fullname.startswith("scipy.")
            or fullname == "fly_ruler_core.compiler._prepare._interpolation"):
            raise AssertionError("unexpected mathematical preparation: " + fullname)
sys.meta_path.insert(0, NoPreparation())
"""


def test_declaration_does_not_import_lowering_or_scipy(tmp_path):
    code = (
        _BLOCK_MATH
        + """
class NoCodegen(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith("fly_ruler_core.codegen") and fullname not in {
            "fly_ruler_core.codegen", "fly_ruler_core.codegen.options",
            "fly_ruler_core.codegen.errors", "fly_ruler_core.codegen._types",
        }:
            raise AssertionError("declaration imported codegen: " + fullname)
sys.meta_path.insert(0, NoCodegen())
from fly_ruler_core import api as fr
@fr.block
def Block():
    table = fr.resource.interpolator(
        "table", [[0, 1, 2, 3]], [0, 1, 4, 9], method="cubic")
    fr.output("y", table(0.5))
@fr.system
def System():
    block = Block("block")
    fr.export(y=block.y)
assert System.build("Root").name == "Root"
@fr.system
def Invalid():
    fr.resource.interpolator("bad", [[0, 1, 1, 3]], [0, 1, 4, 9], method="cubic")
try:
    Invalid.build("Bad")
except ValueError:
    pass
else:
    raise AssertionError("invalid cubic grid accepted")
"""
    )
    subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )


def test_model_identity_and_integrator_resolution_share_prepared_plan(tmp_path):
    declaration = _System.build("Root")
    context = OperationContext(store=tmp_path / "cache")
    first = compiler.prepare(
        declaration, settings=ModelSettings(dt=0.1), context=context
    )
    supplied = ModelSettings(dt=0.1, integrator="ode4")
    second = compiler.prepare(
        declaration,
        settings=supplied,
        context=OperationContext(store=tmp_path / "cache", cache="readonly"),
    )
    canonical = compiler.prepare(
        declaration, settings=ModelSettings(dt=0.1, integrator="rk4"), context=context
    )
    different_dt = compiler.prepare(
        declaration,
        settings=ModelSettings(dt=0.2),
        context=OperationContext(store=tmp_path / "cache", cache="readonly"),
    )
    assert first.program_key != different_dt.program_key
    assert (
        first.plan_key == second.plan_key == canonical.plan_key == different_dt.plan_key
    )
    assert first.program_key != second.program_key == canonical.program_key
    assert supplied.integrator == "ode4"
    assert second.settings.integrator == "rk4"
    for program, expected in [
        (first, 0.9),
        (different_dt, 0.8),
        (second, 1 - 0.1 + 0.1**2 / 2 - 0.1**3 / 6 + 0.1**4 / 24),
    ]:
        model = runtime.bind(compiler.compile(program, target=targets.numpy))
        result = model.discrete_fn(
            0,
            model.x.build(),
            model.xd.build(),
            model.u.build({"Root::q": [0.5]}),
            model.p.default(),
        )
        np.testing.assert_allclose(model.to_numpy(result.x_next), [expected])
    with pytest.raises(ValueError, match="Unknown integrator"):
        compiler.prepare(
            declaration, settings=ModelSettings(integrator="missing-method")
        )


def test_saved_resources_restore_and_generate_without_math_provider(tmp_path):
    declaration = _System.build("Root")
    store = tmp_path / "cache"
    program = compiler.prepare(declaration, context=OperationContext(store=store))
    path = artifacts.save(program, output_dir=tmp_path / "saved")
    raw = tmp_path / "source-ir.json"
    raw.write_text(declaration.ir.to_json())
    code = (
        _BLOCK_MATH
        + """
import numpy as np
from pathlib import Path
from fly_ruler_core import artifacts, compiler, runtime, targets, OperationContext
from fly_ruler_core._core import PySystemIr
from fly_ruler_core.model.assets import SourceAssets
from fly_ruler_core.model.declaration import ModelDeclaration
restored = artifacts.read_program(sys.argv[1])
source = ModelDeclaration(
    PySystemIr.from_json(Path(sys.argv[2]).read_text()), SourceAssets({}))
cached = compiler.prepare(source,
    context=OperationContext(store=Path(sys.argv[3]), cache="readonly"))
assert restored.program_key == cached.program_key
for program in (restored, cached):
    for backend in (targets.numpy, targets.casadi):
        model = runtime.bind(compiler.compile(program, target=backend))
        for q, expected in [(-3.0, 8.0), (-0.5, 0.25), (1.0, 1.0), (3.0, 8.0)]:
            result = model.discrete_fn(
                0, model.x.build(), model.xd.build(),
                model.u.build({"Root::q": [q]}), model.p.default())
            observed = model.y.read(result.y)
            np.testing.assert_allclose(
                model.to_numpy(observed["table"]).reshape(-1),
                [expected], rtol=1e-11, atol=1e-11)
"""
    )
    subprocess.run(
        [sys.executable, "-c", code, str(path), str(raw), str(store)],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )


def test_prepared_resource_projection_cannot_change_model(tmp_path):
    program = compiler.prepare(_System.build("Root"))
    projection = program.resources.to_dict()
    for value in projection.values():
        value["method"] = "invalid"
    model = runtime.bind(compiler.compile(program, target=targets.numpy))
    result = model.discrete_fn(
        0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::q": [0.5]}),
        model.p.default(),
    )
    np.testing.assert_allclose(model.to_numpy(model.y.read(result.y)["table"]), [0.25])


def test_old_incomplete_program_remains_inspectable_but_requires_regeneration():
    path = Path(__file__).parent / "data/effects-layout-v0.2.0/legacy-a"
    assert artifacts.open(path).topology()
    with pytest.raises(ValueError, match="format version 4"):
        artifacts.read_program(path)


def test_saved_program_rejects_stale_identity_after_resource_change(tmp_path):
    from fly_ruler_core.model.program import ModelProgram
    from fly_ruler_core.model.resources import PreparedResources

    original = compiler.prepare(_System.build("Root"))
    changed = original.resources.to_dict()
    for data in changed.values():
        data["extrapolation"] = "polynomial"
    changed_program = ModelProgram(
        plan_bytes=original.plan_bytes,
        plan_key=original.plan_key,
        settings=original.settings,
        system_ir=original.system_ir,
        assets=original.assets,
        resources=PreparedResources(changed),
    )
    assert changed_program.program_key != original.program_key
    path = artifacts.save(changed_program, output_dir=tmp_path / "changed")
    assert artifacts.read_program(path).program_key == changed_program.program_key

    # A stale identity from another program is rejected at the decode boundary.
    import json

    manifest_path = path / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["metadata"]["program_key"] = original.program_key
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="identity does not match"):
        artifacts.read_program(path)

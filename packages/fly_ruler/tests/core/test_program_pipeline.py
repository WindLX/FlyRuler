"""Public program/artifact/export acceptance with real C++ cache collisions."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.model.program import ModelProgram


def _same_name_system(gain: float) -> ModelDeclaration:
    @fr.block
    def Plant() -> None:
        u = fr.input("u", 1)
        x = fr.state("x", 1, default=[0.0])
        fr.dynamics({x: gain * u})
        fr.output("y", x)

    @fr.system
    def System() -> None:
        u = fr.input("u", 1)
        plant = Plant("plant")
        u >> plant.u
        fr.export(y=plant.y)

    return System.build("SameName")


def _run_cpp_step(directory: Path) -> float:
    """Exercise the generated public C++ ABI, not generated source text."""
    restored = fr.artifacts.read_project(directory)
    project = restored.output_dir
    (project / "examples" / "smoke.cpp").write_text(
        """
#include "MODEL_HEADER"
using Model = MODEL_TYPE;
#include <array>
#include <iomanip>
#include <iostream>
int main() {
    Model model;
    std::array<double, Model::N_X> x{}, next{};
    std::array<double, Model::N_XD> xd{}, nextd{};
    std::array<double, Model::N_U> u{1.0};
    std::array<double, Model::N_P> p{};
    std::array<double, Model::N_Y> y{};
    std::array<double, Model::N_E> effects{};
    model.discrete(0.0, x, xd, u, p, next, nextd, y, effects);
    std::cout << std::setprecision(17) << next[0] << '\\n';
}
""".replace("MODEL_HEADER", restored.description.cpp.header).replace(
            "MODEL_TYPE", restored.description.cpp.model_type
        )
    )
    build = project / "build"
    subprocess.run(
        ["cmake", "-S", str(project), "-B", str(build)],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["cmake", "--build", str(build)], check=True, capture_output=True, text=True
    )
    result = subprocess.run(
        [str(build / restored.description.smoke_target)],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip())


@pytest.mark.parametrize("saved_kind", ["model", "target"])
def test_same_name_saved_models_export_distinct_numeric_projects(
    tmp_path: Path, saved_kind: str
) -> None:
    """Same names/settings must not let a later model reuse an earlier coefficient."""
    context = fr.OperationContext(store=tmp_path / "shared-export-cache")
    observed = []
    for gain in (2.0, 3.0):
        program = fr.compiler.prepare(
            _same_name_system(gain), settings=fr.ModelSettings(dt=0.02)
        )
        value = (
            program
            if saved_kind == "model"
            else fr.compiler.compile(program, target=fr.targets.casadi)
        )
        saved = fr.artifacts.save(value, output_dir=tmp_path / f"saved-{gain}")
        restored = fr.artifacts.read_program(saved)
        project = fr.projects.export(
            restored,
            target=fr.targets.CppTarget(project_name="collision"),
            output_dir=tmp_path / f"project-{gain}",
            context=context,
        )
        observed.append(_run_cpp_step(project.output_dir))
    np.testing.assert_allclose(observed, [0.04, 0.06], rtol=0.0, atol=1e-12)


@pytest.mark.parametrize("dt", [0.02, 1])
def test_program_restores_after_original_store_is_removed(
    tmp_path: Path, dt: float
) -> None:
    store = tmp_path / "store"
    program = fr.compiler.prepare(
        _same_name_system(3.0),
        settings=fr.ModelSettings(dt=dt),
        context=fr.OperationContext(store=store),
    )
    saved = fr.artifacts.save(program, output_dir=tmp_path / "saved")
    moved = tmp_path / "moved"
    saved.rename(moved)
    shutil.rmtree(store)
    restored = fr.artifacts.read_program(moved)
    assert restored.program_key == program.program_key
    assert isinstance(restored, ModelProgram)
    assert restored.settings == fr.ModelSettings(dt=dt)
    target = fr.compiler.compile(restored, target=fr.targets.numpy)
    model = fr.runtime.bind(target)
    result = model.discrete_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [1.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(result.x_next, [3.0 * dt], rtol=0.0, atol=1e-12)


def test_saved_settings_are_required_even_for_a_default_model(tmp_path: Path) -> None:
    """Default construction is convenient; the saved numerical contract is explicit."""
    settings = fr.ModelSettings()
    assert (settings.dt, settings.integrator, settings.so3_integrator) == (
        0.01,
        "euler",
        "rkmk",
    )
    program = fr.compiler.prepare(_same_name_system(2.0), settings=settings)
    path = fr.artifacts.save(program, output_dir=tmp_path / "saved") / "manifest.json"
    manifest = json.loads(path.read_bytes())
    fields = manifest["metadata"]["settings"]
    cases = [
        ({k: v for k, v in fields.items() if k != field}, field)
        for field in ("dt", "integrator", "so3_integrator")
    ] + [
        (fields | {"dtt": 0.1}, "dtt"),
        (fields | {"dt": "0.01"}, "dt"),
        (fields | {"dt": True}, "dt"),
        (fields | {"integrator": 42}, "integrator"),
        (fields | {"so3_integrator": "invalid"}, "so3_integrator"),
    ]
    for invalid, field in cases:
        manifest["metadata"]["settings"] = invalid
        path.write_text(json.dumps(manifest))
        with pytest.raises(ValueError) as error:
            fr.artifacts.read_program(path)
        assert f"metadata.settings.{field}" in str(error.value)
        assert str(path) in str(error.value)
    del manifest["metadata"]["settings"]
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match=r"metadata\.settings"):
        fr.artifacts.read_program(path)


def test_artifact_inspection_loads_no_backend_after_public_entry(
    tmp_path: Path,
) -> None:
    program = fr.compiler.prepare(
        _same_name_system(2.0), settings=fr.ModelSettings(dt=0.02)
    )
    saved = fr.artifacts.save(program, output_dir=tmp_path / "saved")
    script = """import importlib.abc
import json
import sys

from fly_ruler_core import artifacts


class NoExecutionEngine(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if (fullname.startswith("fly_ruler_core.runtime.providers")
            or fullname.split(".")[0] in {"casadi", "jax", "torch"}):
            raise AssertionError(
                "inspection tried to import execution engine: " + fullname
            )


sys.meta_path.insert(0, NoExecutionEngine())

reader = artifacts.open(sys.argv[1])
description = reader.describe()
topology = reader.topology()
assert description.settings.dt == 0.02
assert topology["name"] == "SameName"
assert not any(
    name.startswith("fly_ruler_core.runtime.providers")
    or name.split(".")[0] in {"casadi", "jax", "torch"}
    for name in sys.modules
)
print(json.dumps({"dt": description.settings.dt, "name": topology["name"]}))
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(saved)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert json.loads(result.stdout) == {"dt": 0.02, "name": "SameName"}


def test_description_initial_values_match_runtime_buffers(tmp_path: Path) -> None:
    @fr.block
    def Defaults() -> None:
        x = fr.state("x", 2, default=[1.5, -2.0])
        uninitialized = fr.state("uninitialized", 1)
        memory = fr.dstate("memory", 1, default=[3.0])
        gain = fr.param("gain", default=[2.0])
        fr.dynamics({x: x * 0.0, uninitialized: uninitialized * 0.0})
        fr.next_step({memory: memory})
        fr.output("value", x[0] + uninitialized + memory + gain)

    @fr.system
    def System() -> None:
        block = Defaults("plant")
        fr.export(value=block.value)

    program = fr.compiler.prepare(System.build("Defaults"))
    saved = fr.artifacts.save(program, output_dir=tmp_path / "saved")
    description = fr.artifacts.open(saved).describe()
    model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
    for kind, buffer in (
        ("x", model.x.build()),
        ("xd", model.xd.build()),
        ("p", model.p.default()),
    ):
        np.testing.assert_array_equal(description.initial_values[kind], buffer)
    assert description.execution is None
    assert description.spaces["x"].variables == program.layout.spaces["x"].infos
    assert json.loads(description.to_json()) == json.loads(
        fr.artifacts.open(saved).file(fr.artifacts.ArtifactFile.MODEL_INFO).read_bytes()
    )
    wire = json.loads(description.to_json())
    wire["initial_values"]["x"].pop()
    with pytest.raises(ValueError, match=r"initial_values\.x"):
        fr.artifacts.DeploymentDescription.model_validate_json(json.dumps(wire))
    with pytest.raises(TypeError):
        description.initial_values["x"][0] = 999.0
    with pytest.raises(TypeError):
        description.defaults["x"]["Root.plant::x"] = (999.0,)
    values = np.asarray(description.initial_values["x"])
    np.testing.assert_array_equal(
        values[model.x.info("Root.plant::x").slice], [1.5, -2.0]
    )
    np.testing.assert_array_equal(
        values[model.x.info("Root.plant::uninitialized").slice], [0.0]
    )


@pytest.mark.parametrize("threshold", [0, 1024])
def test_nonfinite_defaults_survive_preparation_and_numpy_binding(
    tmp_path: Path, threshold: int
) -> None:
    @fr.block
    def Bounds() -> None:
        limits = fr.param("limits", default=[-np.inf, np.nan, 0.5, np.inf])
        x = fr.state("x", 1, default=np.inf)
        xd = fr.dstate("xd", 1, default=[-np.inf])
        fr.dynamics({x: 0.0})
        fr.next_step({xd: xd})
        fr.output("limits_y", limits)

    @fr.system
    def System() -> None:
        bounds = Bounds("bounds")
        fr.export(y=bounds.limits_y)

    with fr.build_options(fr.BuildOptions(externalize_threshold=threshold)):
        program = fr.compiler.prepare(System.build("Bounds"))
    expected = [-np.inf, np.nan, 0.5, np.inf]
    np.testing.assert_array_equal(program.initialization.vector("p"), expected)
    target = fr.compiler.compile(program, target=fr.targets.numpy)
    saved = fr.artifacts.save(target, output_dir=tmp_path / "bounds")
    description = fr.artifacts.open(saved).describe()
    wire = json.loads(description.to_json())
    assert wire["initial_values"]["p"] == ["-Infinity", "NaN", 0.5, "Infinity"]
    assert wire["defaults"]["p"]["Root.bounds::limits"] == wire["initial_values"]["p"]
    np.testing.assert_array_equal(description.initial_values["p"], expected)
    np.testing.assert_array_equal(
        description.defaults["p"]["Root.bounds::limits"], expected
    )

    model = fr.runtime.bind(saved)
    x, xd, p = model.x.build(), model.xd.build(), model.p.default()
    np.testing.assert_array_equal(x, [np.inf])
    np.testing.assert_array_equal(xd, [-np.inf])
    np.testing.assert_array_equal(p, expected)
    result = model.continuous_fn(0.0, x, xd, model.u.build(), p)
    np.testing.assert_array_equal(result.y, expected)


@pytest.mark.parametrize("kind", ["cpp", "px4"])
def test_project_describes_deployed_capabilities_and_validates_real_files(
    tmp_path: Path, kind: str
) -> None:
    from fly_ruler_core.artifacts import ArtifactFile
    from fly_ruler_core.artifacts.store import _ArtifactStore

    program = fr.compiler.prepare(_same_name_system(2.0))
    target = fr.targets.CppTarget() if kind == "cpp" else fr.targets.Px4Target()
    project = fr.projects.export(
        program, target=target, output_dir=tmp_path / "project"
    )
    description = fr.artifacts.open(project.output_dir).describe()
    assert description.target.project.cpp == project.description.cpp
    assert (
        description.target.project.library_target == project.description.library_target
    )
    assert description.program_key == program.program_key
    assert description.model_capabilities.flow
    assert description.execution.entries["flow"].available
    assert description.execution.entries["discrete"].available
    for role in (
        ArtifactFile.GENERATED_C_SOURCE,
        ArtifactFile.GENERATED_C_HEADER,
        ArtifactFile.WRAPPER_SOURCE,
        ArtifactFile.CMAKE_PROJECT,
        ArtifactFile.README,
        ArtifactFile.GENERATED_C_UNITS,
    ):
        file = project.artifact.file(role)
        assert file.is_relative_to(project.output_dir)
        assert file.is_file()
    inventory = json.loads(
        project.artifact.file(ArtifactFile.PROJECT_INVENTORY).read_text()
    )
    listed = {entry["path"] for entry in inventory["files"]}
    actual = {
        file.relative_to(project.output_dir).as_posix()
        for file in project.output_dir.rglob("*")
        if file.is_file()
        and file.name not in {"manifest.json", "project_inventory.json"}
    }
    assert listed == actual
    # Full consumption validates sources; JSON inspection remains lightweight.
    _ArtifactStore(tmp_path).open(project.output_dir)
    source = project.artifact.file(ArtifactFile.WRAPPER_SOURCE)
    source.write_text(source.read_text() + "\n// modified after export\n")
    with pytest.raises(ValueError, match="checksum|inventory"):
        _ArtifactStore(tmp_path).open(project.output_dir)
    assert fr.artifacts.open(project.output_dir).describe().name == program.name
    info = project.artifact.file(ArtifactFile.MODEL_INFO)
    info.write_bytes(b"{}")
    with pytest.raises(ValueError, match="checksum.*flyruler_model.json"):
        fr.artifacts.open(project.output_dir).describe()
    assert fr.artifacts.open(project.output_dir).topology()["name"] == program.name


@pytest.mark.parametrize("dialect", ["numpy", "casadi"])
def test_explicit_runtime_provider_matches_saved_backend_options(
    tmp_path: Path,
    dialect: str,
) -> None:
    from dataclasses import replace

    from fly_ruler_core import backends

    provider = replace(
        {"numpy": backends.numpy, "casadi": backends.casadi}[dialect],
        name=f"pipeline_{dialect}",
        options={"revision": "one"},
    )
    program = fr.compiler.prepare(
        _same_name_system(2.0), settings=fr.ModelSettings(dt=0.02)
    )
    generated = fr.compiler.compile(program, target=fr.targets.PythonTarget(provider))
    saved = fr.artifacts.save(generated, output_dir=tmp_path / "saved")
    runtime_provider = replace(
        provider.runtime_factory(), name=provider.name, options=provider.options
    )
    model = fr.runtime.bind(saved, backend=runtime_provider)
    result = model.discrete_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [1.0]}),
        model.p.default(),
    )
    assert (
        result.x_next.shape
        == model.target_program.description.entries["discrete"].results[0].shape
    )
    np.testing.assert_allclose(model.to_numpy(result.x_next).reshape(-1), [0.04])
    wrong = replace(runtime_provider, options={"revision": "two"})
    with pytest.raises(ValueError, match="backend.*options"):
        fr.runtime.bind(saved, backend=wrong)


def test_model_semantics_and_compilation_options_cannot_be_mixed() -> None:

    with pytest.raises(TypeError, match="settings must be ModelSettings"):
        fr.compiler.prepare(_same_name_system(2.0), settings=fr.CompileOptions())
    program = fr.compiler.prepare(_same_name_system(2.0))
    with pytest.raises(TypeError, match="options must be CompileOptions"):
        fr.compiler.compile(program, options=fr.ModelSettings())
    with pytest.raises(TypeError, match="ModelProgram"):
        fr.compiler.compile(_same_name_system(2.0))


def test_restored_model_assets_are_owned_without_global_registration(
    tmp_path: Path,
) -> None:
    """Two portable sources can generate independently in a fresh process."""
    from fly_ruler_core.api import BuildOptions, build_options

    saved = []
    for offset in (2.0, 5.0):
        with build_options(BuildOptions(externalize_threshold=0)):

            @fr.block
            def Plant(value: float = offset) -> None:
                x = fr.state("x", 1, default=[value])
                table = fr.resource.interpolator(
                    "table", [[0.0, 1.0]], [value, value + 1.0]
                )
                fr.dynamics({x: table(x[0])})
                fr.output("y", x)

            @fr.system
            def Root() -> None:
                plant = Plant("plant")
                fr.export(y=plant.y)

            program = fr.compiler.prepare(Root.build("Root"))
            saved.append(fr.artifacts.save(program, output_dir=tmp_path / str(offset)))

    script = """
import sys
import numpy as np
from fly_ruler_core import artifacts, compiler, runtime, targets

programs = [artifacts.read_program(path) for path in sys.argv[1:]]
for program, expected in zip(programs, (2.0, 5.0)):
    for target in (targets.numpy, targets.casadi):
        first = runtime.bind(compiler.compile(program, target=target))
        np.testing.assert_allclose(
            first.to_numpy(first.x.build()).reshape(-1), [expected]
        )
        derivative = first.continuous_fn(
            0.0, first.x.build(), first.xd.build(), first.u.build(), first.p.default()
        ).xdot
        np.testing.assert_allclose(
            first.to_numpy(derivative).reshape(-1), [2.0 * expected]
        )
    """
    subprocess.run(
        [sys.executable, "-c", script, *map(str, saved)],
        check=True,
        capture_output=True,
        text=True,
    )


def test_model_topology_projection_does_not_mutate_prepared_facts() -> None:
    program = fr.compiler.prepare(_same_name_system(2.0))
    topology = program.system_ir
    topology["name"] = "changed"
    topology["blocks"].clear()
    assert program.name == "SameName"
    assert program.system_ir["name"] == "SameName"
    assert program.system_ir["blocks"]


def test_read_target_never_imports_execution_or_generation(tmp_path: Path) -> None:
    """A saved target can be handed to an exporter without binding its backend."""
    program = fr.compiler.prepare(
        _same_name_system(2.0), settings=fr.ModelSettings(dt=0.02)
    )
    saved = [
        fr.artifacts.save(
            fr.compiler.compile(program, target=target), output_dir=tmp_path / name
        )
        for name, target in (("numpy", fr.targets.numpy), ("casadi", fr.targets.casadi))
    ]
    script = """
import importlib.abc
import sys
from fly_ruler_core import artifacts

class NoExecution(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith((
            "fly_ruler_core.runtime",
            "fly_ruler_core.codegen.python.generator",
            "fly_ruler_core.codegen.casadi",
        )):
            raise AssertionError("read_target crossed stages: " + fullname)
        if fullname.split(".")[0] in ("casadi", "jax"):
            raise AssertionError("optional backend import: " + fullname)

sys.meta_path.insert(0, NoExecution())
for path, backend in zip(sys.argv[1:], ("numpy", "casadi")):
    target = artifacts.read_target(path)
    assert target.program.name == "SameName"
    assert target.program.settings.dt == 0.02
    assert target.description.backend == backend
    assert target.program.layout.spaces["x"].total_size == 1
"""
    subprocess.run(
        [sys.executable, "-c", script, *map(str, saved)],
        check=True,
        capture_output=True,
        text=True,
    )


def test_target_cache_concurrent_repair_and_failed_refresh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Lock
    from time import sleep

    from fly_ruler_core.artifacts import ArtifactFile
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    program = fr.compiler.prepare(_same_name_system(2.0))
    store = tmp_path / "cache"
    original = _PythonModuleGenerator._render_source
    calls = 0
    lock = Lock()

    def render(self, *args, **kwargs):
        nonlocal calls
        with lock:
            calls += 1
        sleep(0.03)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(_PythonModuleGenerator, "_render_source", render)

    def generate():
        return fr.compiler.compile(
            program, target=fr.targets.numpy, context=fr.OperationContext(store=store)
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        left, right = list(pool.map(lambda _: generate(), range(2)))
    assert calls == 1
    assert left.artifact.key == right.artifact.key
    source = left.artifact.file(ArtifactFile.BACKEND_SOURCE)
    source.write_text("damaged")
    with pytest.raises(ValueError, match="checksum|size"):
        fr.compiler.compile(
            program,
            target=fr.targets.numpy,
            context=fr.OperationContext(store=store, cache="readonly"),
        )
    repaired = generate()
    assert calls == 2
    saved = source.read_bytes()

    def fail(*args, **kwargs):
        raise RuntimeError("deliberate generation failure")

    monkeypatch.setattr(_PythonModuleGenerator, "_render_source", fail)
    with pytest.raises(RuntimeError, match="deliberate generation failure"):
        fr.compiler.compile(
            program,
            target=fr.targets.numpy,
            context=fr.OperationContext(store=store, cache="refresh"),
        )
    restored = fr.compiler.compile(
        program,
        target=fr.targets.numpy,
        context=fr.OperationContext(store=store, cache="readonly"),
    )
    assert restored.artifact.key == repaired.artifact.key
    assert source.read_bytes() == saved


def test_prepare_readonly_hit_and_corrupt_plan_repair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fly_ruler_core.compiler._prepare import _plan

    definition = _same_name_system(2.0)
    context = fr.OperationContext(store=tmp_path)
    first = fr.compiler.prepare(definition, context=context)
    original = _plan._compile_plan

    def fail(*args, **kwargs):
        raise AssertionError("readonly must not compile")

    monkeypatch.setattr(_plan, "_compile_plan", fail)
    restored = fr.compiler.prepare(
        definition, context=fr.OperationContext(store=tmp_path, cache="readonly")
    )
    assert restored.plan_key == first.plan_key
    plans = list(tmp_path.rglob("compiled_plan.bin.zst"))
    assert len(plans) == 1
    plans[0].write_bytes(b"damaged")
    with pytest.raises(ValueError, match="checksum|size"):
        fr.compiler.prepare(
            definition, context=fr.OperationContext(store=tmp_path, cache="readonly")
        )
    monkeypatch.setattr(_plan, "_compile_plan", original)
    repaired = fr.compiler.prepare(definition, context=context)
    assert repaired.layout == first.layout


def test_generation_creates_no_execution_instances_and_binding_needs_no_generator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fly_ruler_core.runtime import casadi as casadi_binding
    from fly_ruler_core.runtime import native as native_binding
    from fly_ruler_core.runtime.instance import RuntimeInstance

    program = fr.compiler.prepare(
        _same_name_system(2.0), settings=fr.ModelSettings(dt=0.02)
    )
    saved = []

    def forbidden(*args, **kwargs):
        raise AssertionError("generation attempted execution binding")

    with monkeypatch.context() as patch:
        patch.setattr(RuntimeInstance, "__post_init__", forbidden)
        patch.setattr(casadi_binding, "_bind_graph", forbidden)
        patch.setattr(native_binding, "_load_native_functions", forbidden)
        for index, choice in enumerate(
            (
                fr.targets.numpy,
                fr.targets.jax,
                fr.targets.casadi,
                fr.targets.NativeTarget(),
            )
        ):
            generated = fr.compiler.compile(program, target=choice)
            saved.append(
                str(fr.artifacts.save(generated, output_dir=tmp_path / str(index)))
            )
    script = """
import importlib.abc
import sys

class NoGeneration(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith("fly_ruler_core.codegen") and fullname not in {
            "fly_ruler_core.codegen", "fly_ruler_core.codegen.options",
            "fly_ruler_core.codegen.errors", "fly_ruler_core.codegen._types",
        }:
            raise AssertionError("binding imported generation: " + fullname)

sys.meta_path.insert(0, NoGeneration())
import numpy as np
from fly_ruler_core import runtime
for path in sys.argv[1:]:
    model = runtime.bind(path)
    result = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(),
        model.u.build({"Root::u": [1.0]}), model.p.default(),
    )
    np.testing.assert_allclose(model.to_numpy(result.x_next).ravel(), [0.04])
    assert model.program is model.target_program.program
    assert model.target_program is model.target_program
"""
    subprocess.run(
        [sys.executable, "-c", script, *saved],
        check=True,
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize("kind", ["numpy", "casadi", "native", "native_batch"])
def test_saved_execution_contract_drives_real_calls(tmp_path: Path, kind: str) -> None:
    """Use the saved contract's shapes and ordered fields to call every real entry."""
    choices = {
        "numpy": fr.targets.numpy,
        "casadi": fr.targets.casadi,
        "native": fr.targets.NativeTarget(),
        "native_batch": fr.targets.NativeBatchTarget(batch_size=3),
    }
    program = fr.compiler.prepare(
        _same_name_system(2.0), settings=fr.ModelSettings(dt=0.02)
    )
    target = fr.compiler.compile(program, target=choices[kind])
    restored = fr.artifacts.read_target(
        fr.artifacts.save(target, output_dir=tmp_path / kind)
    )
    model = fr.runtime.bind(restored)
    for name, function in (
        ("continuous", model.continuous_fn),
        ("discrete", model.discrete_fn),
        ("constrain", model.constrain_fn),
        ("observe", model.observe_fn),
        ("flow", model.flow_fn),
    ):
        entry = restored.description.entries[name]
        assert entry.available
        values = []
        for argument in entry.arguments:
            if argument.name == "duration_s":
                value = np.full(argument.shape, 0.05)
            elif argument.space == "u":
                value = np.ones(argument.shape)
            else:
                value = np.zeros(argument.shape)
            values.append(
                float(value) if argument.space is None and value.ndim == 0 else value
            )
        result = function(*values)
        outputs = result if name in ("continuous", "discrete") else (result,)
        for value, field in zip(outputs, entry.results, strict=True):
            actual = model.to_numpy(value)
            assert actual.shape == field.shape
            expected = (
                2.0
                if name == "continuous" and field.name == "xdot"
                else 0.04
                if name == "discrete" and field.name in ("x_next", "y")
                else 0.1
                if name == "flow"
                else 0.0
            )
            np.testing.assert_allclose(actual, expected)
    if kind == "casadi":
        assert restored.description.block_modes


@pytest.mark.parametrize("damage", ["contract", "rank", "layout", "execution_version"])
def test_target_contract_damage_rejected_without_losing_model(
    tmp_path: Path,
    damage: str,
) -> None:
    """Reject mismatched ABI or old sources while retaining reusable saved math."""
    settings = fr.ModelSettings(dt=0.125, integrator="rk4", so3_integrator="projected")
    context = fr.OperationContext(store=tmp_path / "cache")
    original = fr.compiler.prepare(
        _same_name_system(2.0), settings=settings, context=context
    )
    generated = fr.compiler.compile(original, target=fr.targets.numpy, context=context)
    saved = fr.artifacts.save(generated, output_dir=tmp_path / "saved").rename(
        tmp_path / "moved"
    )
    shutil.rmtree(tmp_path / "cache")
    manifest_path = saved / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if damage in ("contract", "rank"):
        manifest["metadata"]["execution"]["entries"]["discrete"]["arguments"][1][
            "shape"
        ] = [99] if damage == "contract" else [1, 1]
    elif damage == "execution_version":
        manifest["metadata"]["execution"]["version"] = 999
    elif damage == "layout":
        manifest["metadata"]["execution"]["program_key"] = "another-model"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(
        ValueError, match="execution contract|Unsupported TargetProgram format"
    ):
        fr.artifacts.read_target(saved)
    program = fr.artifacts.read_program(saved)
    assert program.settings == settings
    assert program.layout == original.layout
    np.testing.assert_array_equal(program.initialization.vector("x"), [0.0])
    model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
    step = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), np.ones(1), model.p.default()
    )
    np.testing.assert_allclose(step.x_next, [0.25])


def test_generation_provenance_is_not_reinterpreted_when_loading_or_exporting(
    tmp_path: Path,
) -> None:
    """Execute and export a closed graph from effective facts, not the request."""
    target = fr.compiler.compile(
        fr.compiler.prepare(_same_name_system(2.0)), target=fr.targets.casadi
    )
    saved = fr.artifacts.save(target, output_dir=tmp_path / "saved")
    manifest_path = saved / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["metadata"]["casadi_options"] = {"block_mode": "unknown-future-policy"}
    manifest_path.write_text(json.dumps(manifest))
    restored = fr.artifacts.read_target(saved)
    model = fr.runtime.bind(restored)
    step = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), np.ones(1), model.p.default()
    )
    np.testing.assert_allclose(model.to_numpy(step.x_next), [[0.02]])
    project = fr.projects.export(
        restored,
        target=fr.targets.CppTarget(project_name="collision"),
        output_dir=tmp_path / "cpp",
    )
    assert _run_cpp_step(project.output_dir) == pytest.approx(0.02)


def test_saved_layout_mismatch_is_rejected_even_with_valid_file_checksums(
    tmp_path: Path,
) -> None:
    """Reject a valid-checksum layout that disagrees with the mathematical plan."""
    from fly_ruler_core.artifacts.store import _ArtifactStore
    from fly_ruler_core.artifacts.types import ArtifactFile

    target = fr.compiler.compile(
        fr.compiler.prepare(_same_name_system(2.0)), target=fr.targets.numpy
    )
    saved = fr.artifacts.save(target, output_dir=tmp_path / "saved")
    store = _ArtifactStore(saved.parent)
    artifact = store.open(saved)
    layout_path = artifact.file(ArtifactFile.LAYOUT)
    layout = json.loads(layout_path.read_text())
    layout["x"]["variables"][0]["start"] = 99
    store.write_json(layout_path, layout)
    store.publish(
        saved,
        kind=artifact.kind,
        key=artifact.key,
        metadata=json.loads(artifact.manifest_path.read_bytes())["metadata"],
        dependencies={},
        files=artifact.files,
    )
    with pytest.raises(ValueError, match="Saved layout does not match"):
        fr.artifacts.read_target(saved)


def test_generation_with_resources_never_binds_runtime(tmp_path: Path) -> None:
    """After loading the public entry, generation never loads runtime providers."""
    script = """
import importlib.abc
import sys
from pathlib import Path
import fly_ruler_core as fr
from fly_ruler_core import artifacts, compiler, targets, OperationContext
class NoRuntime(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith("fly_ruler_core.runtime"):
            raise AssertionError("generation imported runtime: " + fullname)
sys.meta_path.insert(0, NoRuntime())
@fr.block
def Plant():
    u = fr.input("u", 1)
    x = fr.state("x", 1)
    table = fr.resource.interpolator(
        "table", [[0, 1, 2, 3]], [0, 1, 4, 9], method="cubic")
    fr.dynamics({x: table(u)})
    fr.output("y", x)
@fr.system
def System():
    u = fr.input("u", 1)
    plant = Plant("plant")
    u >> plant.u
    fr.export(y=plant.y)
root = Path(sys.argv[1])
program = compiler.prepare(System.build("Closed"))
for name, target in (("numpy", targets.numpy), ("jax", targets.jax),
                     ("casadi", targets.casadi), ("native", targets.NativeTarget()),
                     ("batch", targets.NativeBatchTarget(batch_size=2))):
    generated = compiler.compile(
        program, target=target, context=OperationContext(store=root / "cache"))
    artifacts.save(generated, output_dir=root / name)
"""
    subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    for name in ("numpy", "jax", "casadi", "native", "batch"):
        model = fr.runtime.bind(tmp_path / name)
        result = model.discrete_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build(
                {"Root::u": np.full((2, 1), 1.5) if name == "batch" else [1.5]}
            ),
            model.p.default(),
        )
        np.testing.assert_allclose(model.to_numpy(result.x_next), 0.0225)

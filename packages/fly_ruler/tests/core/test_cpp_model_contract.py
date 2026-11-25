"""通过真实 C++ 程序核对模型设置、布局、初始化和执行契约。"""

from __future__ import annotations

import json
import subprocess
from dataclasses import asdict, replace
from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core._core import PySystemIr

from .scenarios import EffectCatalogSystem


@fr.block
def Plant() -> None:
    x = fr.state("x", 2, default=[1.5, -2.0], unit="m")
    missing = fr.state("missing", 1)
    q = fr.state(
        "q",
        4,
        default=[2.0, 0.0, 0.0, 0.0],
        manifold="SO3",
    )
    memory = fr.dstate("memory", 2, default=[3.0, 4.0])
    matrix = fr.param(
        "matrix", default=[[1.0, 2.0], [3.0, 4.0]], description="矩阵🚀\x00gain"
    )
    sign = fr.param("sign", default=[-0.0])
    table = fr.resource.interpolator("table", [[0.0, 1.0]], [1.0, 2.0])
    fr.dynamics(
        {
            x: matrix @ x + fr.time(),
            missing: table(x[0]),
            q: fr.math.vector([0.0, 0.0, 0.5]),
        }
    )
    fr.next_step({memory: memory + 1.0})
    fr.output("value", x[0] + memory[0] + sign)
    fr.effect("positive", x[0] > 0.0, description="位移为正")


@fr.system
def System() -> None:
    plant = Plant("plant")
    fr.export(value=plant.value)


def _build_inspection(project, *, driver: str = "inspect.cpp") -> dict:
    model_root = project.artifact.file(
        fr.artifacts.ArtifactFile.WRAPPER_SOURCE
    ).parents[1]
    root = project.output_dir.parent / (
        "inspect-" + project.output_dir.name + "-" + Path(driver).stem
    )
    root.mkdir()
    (root / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.20)\n"
        "project(wrapper_check LANGUAGES C CXX)\n"
        f'include("{model_root}/cmake/model.cmake")\n'
        "find_package(Threads REQUIRED)\n"
        "add_executable(inspect inspect.cpp)\n"
        f"target_link_libraries(inspect PRIVATE {project.description.library_target} "
        "Threads::Threads)\n"
    )
    if project.description.kind == "px4_module":
        platform = Path(__file__).parent / "data/px4-host"
        with (root / "CMakeLists.txt").open("a") as stream:
            stream.write(
                f'add_executable(px4_entry "{model_root}/'
                f'{project.description.module_name}_main.cpp" "{platform}/main.cpp")\n'
                f'target_include_directories(px4_entry PRIVATE "{platform}")\n'
                "target_compile_definitions(px4_entry PRIVATE "
                f"TEST_MODULE_MAIN={project.description.module_name}_main)\n"
                "target_link_libraries(px4_entry PRIVATE "
                f"{project.description.library_target})\n"
                "add_dependencies(inspect px4_entry)\n"
            )
    source = (Path(__file__).parent / "data/cpp-model-contract" / driver).read_text()
    source = source.replace("MODEL_HEADER", project.description.cpp.header)
    source = source.replace("MODEL_TYPE", project.description.cpp.model_type)
    (root / "inspect.cpp").write_text(source)
    if project.description.entries["observe"].available:
        with (root / "CMakeLists.txt").open("a") as stream:
            stream.write(
                "target_compile_definitions(inspect PRIVATE TEST_HAS_OBSERVE)\n"
            )
    external = project.description.cpp.constructor == "resource_path"
    if external:
        with (root / "CMakeLists.txt").open("a") as stream:
            stream.write(
                "target_compile_definitions(inspect PRIVATE TEST_EXTERNAL_RESOURCES)\n"
            )
    build = root / "build"
    for command in (
        ["cmake", "-S", str(root), "-B", str(build), "-DCMAKE_BUILD_TYPE=Debug"],
        ["cmake", "--build", str(build), "--target", "inspect", "--parallel", "2"],
    ):
        subprocess.run(command, check=True, capture_output=True, text=True)
    if project.description.kind == "px4_module":
        subprocess.run(
            [str(build / "px4_entry")], check=True, capture_output=True, text=True
        )
    command = [str(build / "inspect")]
    if external:
        command.append(
            str(project.artifact.file(fr.artifacts.ArtifactFile.NATIVE_RESOURCES))
        )
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    ("mode", "kind", "so3"),
    [
        ("external_npz", "cpp", "rkmk"),
        ("embedded", "cpp", "projected"),
        ("embedded", "px4", "rkmk"),
    ],
)
def test_cpp_model_facts_and_initialization_match_python(
    tmp_path: Path, mode: str, kind: str, so3: str
) -> None:
    with fr.build_options(fr.BuildOptions(externalize_threshold=0)):
        program = fr.compiler.prepare(
            System.build("Model事实"),
            settings=fr.ModelSettings(dt=0.02, integrator="rk4", so3_integrator=so3),
        )
    generated = fr.compiler.compile(program, target=fr.targets.casadi)
    model = fr.runtime.bind(generated)
    project = fr.projects.export(
        generated,
        target=(
            fr.targets.CppTarget(resource_mode=mode)
            if kind == "cpp"
            else fr.targets.Px4Target(resource_mode=mode)
        ),
        output_dir=tmp_path / "cpp",
    )
    actual = _build_inspection(project)
    deployed = fr.artifacts.open(project.output_dir).describe()
    assert deployed.execution.entries == project.description.entries
    assert actual["generation"]["program_key"] == deployed.program_key
    assert (
        actual["generation"]["library_target"] == deployed.target.project.library_target
    )
    assert json.loads(deployed.to_json()) == json.loads(
        (project.output_dir / "flyruler_model.json").read_bytes()
    )
    assert actual["settings"] == asdict(program.settings)
    assert actual["name"] == program.name
    assert actual["order"] == list(program.layout.execution_order)
    ids = {
        name: index
        for index, name in enumerate(
            ("none", "x", "xdot", "xd", "u", "p", "y", "effects")
        )
    }
    for (key, space), cpp in zip(
        program.layout.spaces.items(), actual["spaces"], strict=True
    ):
        assert (cpp["id"], cpp["kind"], cpp["size"]) == (
            ids[key],
            space.kind,
            space.total_size,
        )
        assert cpp["variables"] == [
            {
                "name": v.name,
                "path": v.path,
                "kind": v.kind,
                "shape": list(v.dim),
                "start": v.start,
                "size": v.size,
                "dtype": v.dtype,
                "unit": v.unit,
                "description": v.description,
                "has_default": v.has_default,
                "manifold": v.manifold or "",
                "representation": v.representation or "",
            }
            for v in space.infos
        ]
    assert actual["pairs"] == [
        [pair.storage.path, list(pair.storage.dim), list(pair.tangent.dim)]
        for pair in program.layout.state_pairs
    ]
    cpp_entries = {value["name"]: value for value in actual["entries"]}
    for name, entry in project.description.entries.items():
        cpp = cpp_entries[name]
        assert (
            cpp["name"],
            cpp["available"],
            cpp["symbol"],
            cpp["time"],
            cpp["duration"],
        ) == (
            name,
            entry.available,
            entry.symbol,
            entry.time_semantics,
            entry.duration_constraint,
        )
        for group, values in (
            ("arguments", entry.arguments),
            ("results", entry.results),
        ):
            assert cpp[group] == [
                {
                    "name": value.name,
                    "space": ids[value.space or "none"],
                    "shape": list(value.shape),
                    "dtype": value.dtype,
                    "unit": value.unit or "",
                    "accepts_shared": value.shared_shape is not None,
                }
                for value in values
            ]
    facts = actual["generation"]
    description = project.description
    for key, value in {
        "kind": description.kind,
        "name": description.name,
        "library_target": description.library_target,
        "resource_mode": description.resource_mode,
        "denormal_mode": description.denormal_mode,
        "generator_version": description.generator_version,
        "casadi_version": description.casadi_version,
        "source_target_key": description.source_target_key or "",
        "module_name": description.module_name or "",
        "cmake_minimum": description.cmake_minimum or "",
        "build_system": description.build_system,
        "cxx_standard": description.cxx_standard,
        "resource_abi_version": description.resource_abi_version,
    }.items():
        assert facts[key] == value
    assert facts["program_key"] == program.program_key
    assert facts["plan_key"] == program.plan_key
    assert facts["project_key"] == project.artifact.key
    report = project.description.optimization
    assert facts["enabled"] == report.enabled
    assert facts["removed"] == [
        [r.block_path, r.kind, r.name] for r in report.removed_roots
    ]
    assert facts["entries"] == [
        [
            e.entry,
            e.strategy,
            e.total,
            e.retained,
            [[r.block_path, r.kind, r.name] for r in e.roots],
        ]
        for e in report.entries
    ]
    assert facts["blocks"] == [
        [b.path, b.mode, b.source, b.reason, b.cost, b.budget, b.pruned]
        for b in project.description.block_decisions
    ]
    for kind, cpp in zip(("x", "xd", "p"), actual["initial"], strict=True):
        expected = program.initialization.vector(kind)
        np.testing.assert_array_equal(cpp, expected)
        np.testing.assert_array_equal(np.signbit(cpp), np.signbit(expected))
    arguments = (
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build(),
        model.p.default(),
    )
    np.testing.assert_allclose(
        actual["xdot"], model.to_numpy(model.continuous_fn(*arguments).xdot).reshape(-1)
    )
    for value, expected in zip(
        actual["step"], model.discrete_fn(*arguments), strict=True
    ):
        np.testing.assert_allclose(
            value, model.to_numpy(expected).reshape(-1), rtol=1e-12, atol=1e-12
        )
    np.testing.assert_allclose(
        actual["observe"], model.to_numpy(model.observe_fn(*arguments)).reshape(-1)
    )
    np.testing.assert_allclose(
        actual["constrained"],
        model.to_numpy(model.constrain_fn(*arguments)).reshape(-1),
    )
    for duration, actual_flow in zip(
        (0.0037, program.settings.dt, 0.25), actual["flows"], strict=True
    ):
        np.testing.assert_allclose(
            actual_flow,
            model.to_numpy(model.flow_fn(0.31, *arguments[1:], duration)).reshape(-1),
            rtol=1e-12,
            atol=1e-12,
        )
    assert actual["allocations"] == 0


def test_cpp_empty_spaces_and_initialization_without_kernel_resources(
    tmp_path: Path,
) -> None:
    @fr.system
    def Empty() -> None:
        pass

    project = fr.projects.export(
        fr.compiler.prepare(Empty.build("Empty")),
        target=fr.targets.CppTarget(),
        output_dir=tmp_path / "empty",
    )
    actual = _build_inspection(project)
    assert actual["initial"] == [[], [], []]
    assert actual["allocations"] == 0


def test_large_defaults_use_resource_storage_without_source_growth(
    tmp_path: Path,
) -> None:
    sizes = []
    for count in (8, 8192):

        @fr.block
        def Memory(count: int = count) -> None:
            state = fr.dstate("memory", count, default=np.arange(count, dtype=float))
            fr.next_step({state: state})
            fr.output("value", state[0])

        @fr.system
        def Root() -> None:
            block = Memory("memory")
            fr.export(value=block.value)

        program = fr.compiler.prepare(Root.build("Defaults"))
        project = fr.projects.export(
            program, target=fr.targets.CppTarget(), output_dir=tmp_path / str(count)
        )
        sizes.append(
            project.artifact.file(fr.artifacts.ArtifactFile.WRAPPER_SOURCE)
            .stat()
            .st_size
        )
        actual = _build_inspection(project)
        np.testing.assert_array_equal(actual["initial"][1], np.arange(count))
        np.testing.assert_array_equal(actual["step"][1], np.arange(count))
        assert actual["allocations"] == 0
    assert sizes[1] - sizes[0] < 1024


def test_cpp_euler_flow_is_one_step_and_does_not_commit_discrete_state(
    tmp_path: Path,
) -> None:
    @fr.block
    def Plant() -> None:
        x = fr.state("x", 1, default=[0.5])
        memory = fr.dstate("memory", 1, default=[3.0])
        fr.dynamics({x: x + memory + fr.time()})
        fr.next_step({memory: memory + 100.0})
        fr.output("y", x + memory + fr.time())
        fr.effect("at_endpoint", x > 0.0)

    @fr.system
    def Root() -> None:
        plant = Plant("plant")
        fr.export(y=plant.y)

    program = fr.compiler.prepare(
        Root.build("Euler"), settings=fr.ModelSettings(dt=0.02, integrator="euler")
    )
    project = fr.projects.export(
        program, target=fr.targets.CppTarget(), output_dir=tmp_path / "euler"
    )
    actual = _build_inspection(project)
    for duration, endpoint in zip((0.0037, 0.02, 0.25), actual["flows"], strict=True):
        np.testing.assert_allclose(endpoint, [0.5 + (0.5 + 3.0 + 0.31) * duration])
    assert actual["initial"][1] == [3.0]
    assert actual["step"][0] == pytest.approx([0.57])
    assert actual["step"][1] == [103.0]
    assert actual["step"][2] == pytest.approx([3.59])
    assert actual["allocations"] == 0


def test_cpp_flow_does_not_evaluate_observation_effect_or_history(
    tmp_path: Path,
) -> None:
    @fr.block
    def Plant() -> None:
        x = fr.state("x", 1, default=[0.5])
        memory = fr.dstate("memory", 1, default=[3.0])
        fr.dynamics({x: 2.0})
        poison = fr.math.log(-x)
        fr.next_step({memory: poison})
        fr.output("y", poison)
        fr.effect("poison", poison)

    @fr.system
    def Root() -> None:
        plant = Plant("plant")
        fr.export(y=plant.y)

    project = fr.projects.export(
        fr.compiler.prepare(Root.build("IsolatedFlow")),
        target=fr.targets.CppTarget(),
        output_dir=tmp_path / "flow",
    )
    assert _build_inspection(project, driver="flow_only.cpp")["flow"] == 1.0


@pytest.mark.parametrize("case", ["selected", "disabled", "empty", "legacy"])
def test_cpp_effect_catalog_is_independent_of_runtime_layout(
    tmp_path: Path, case: str
) -> None:
    selection = False if case == "disabled" else frozenset({"control"})
    if case == "empty":
        selection = False
    with fr.build_options(fr.BuildOptions(include_effects=selection)):
        source = EffectCatalogSystem.build("CatalogModel", case != "empty")
    if case == "legacy":
        raw = json.loads(source.ir.to_json())
        del raw["effect_catalog"]
        source = replace(source, ir=PySystemIr.from_json(json.dumps(raw)))

    program = fr.compiler.prepare(source)
    compiled = fr.compiler.compile(program, target=fr.targets.casadi)
    project = fr.projects.export(
        compiled, target=fr.targets.CppTarget(), output_dir=tmp_path / "cpp"
    )
    actual = _build_inspection(project, driver="effect_catalog.cpp")
    expected = {
        "Root.branch.plant::detail": "allocation_debug",
        "Root.branch.plant::error": "control",
        "Root.branch::command": "control",
        "Root.branch::residual": "allocation_debug",
        "Root::summary": "control",
    }
    if case == "empty":
        expected = {}
    assert actual["catalog"] == (None if case == "legacy" else expected)
    retained = (
        ["Root.branch.plant::error", "Root.branch::command", "Root::summary"]
        if case in ("selected", "legacy")
        else []
    )
    assert actual["retained"] == retained
    assert actual["n_e"] == len(retained)

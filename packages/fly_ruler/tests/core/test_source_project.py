"""源码工程闭包可搬迁恢复并构建原源码，不重新 lowering。"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest


@fr.block
def Plant() -> None:
    u = fr.input("u", 1)
    x = fr.state("x", 1, default=[1.5])
    memory = fr.dstate("memory", 2, default=[3.0, 4.0])
    gain = fr.param("gain", default=[[1.0, 2.0], [3.0, 4.0]])
    table = fr.resource.interpolator("table", [[0.0, 1.0, 2.0]], [1.0, 3.0, 5.0])
    fr.dynamics({x: table(u)})
    fr.next_step({memory: memory + 1.0})
    fr.output("y", x + gain[0, 1] + memory[0])


@fr.system
def System() -> None:
    u = fr.input("u", 1)
    plant = Plant("plant")
    u >> plant.u
    fr.export(y=plant.y)


def _program():
    with fr.build_options(fr.BuildOptions(externalize_threshold=0)):
        return fr.compiler.prepare(
            System.build("Portable"),
            settings=fr.ModelSettings(dt=0.02, integrator="rk4"),
        )


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
def test_saved_project_restores_and_builds_without_original_cache_or_provider(
    tmp_path: Path, mode: str
) -> None:
    program = _program()
    context = fr.OperationContext(store=tmp_path / "cache")
    source = fr.compiler.compile(program, target=fr.targets.casadi, context=context)
    project = fr.projects.export(
        source,
        target=fr.targets.CppTarget(project_name="Portable Model", resource_mode=mode),
        output_dir=tmp_path / "original",
        context=context,
    )
    assert project.description.source_target_key == source.artifact.key
    expected = project.description
    for directory in ("build", "install", "log"):
        (project.output_dir / directory).mkdir()
        (project.output_dir / directory / "local-only").write_text(
            "not a generated file"
        )
    saved = fr.artifacts.save(project, output_dir=tmp_path / "saved")
    moved = tmp_path / "moved project"
    saved.rename(moved)
    shutil.rmtree(project.output_dir)
    shutil.rmtree(context.store)
    readme = moved / "README.md"
    original_readme = readme.read_bytes()
    original_mtime = readme.stat().st_mtime_ns
    restored = fr.artifacts.read_project(moved / "manifest.json")
    assert readme.read_bytes() == original_readme
    assert readme.stat().st_mtime_ns == original_mtime
    assert restored.description == expected
    assert restored.output_dir == moved
    assert restored.compilation_report is None
    assert restored.program.program_key == program.program_key
    assert restored.program.layout == program.layout
    assert restored.program.analysis == program.analysis
    assert restored.program.settings == program.settings
    for space in ("x", "xd", "p"):
        np.testing.assert_array_equal(
            restored.program.initialization.vector(space),
            program.initialization.vector(space),
        )
    assert not any(
        (moved / directory).exists() for directory in ("build", "install", "log")
    )

    # The cold reader must not load a backend/provider or regenerate any source.
    script = """
import importlib.abc
import sys
import subprocess
from pathlib import Path
import fly_ruler_core as fr
class NoGeneration(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if (fullname.startswith((
            "fly_ruler_core.codegen.casadi", "fly_ruler_core.codegen.python",
            "fly_ruler_core.compiler._prepare",
        )) or fullname.split(".")[0] in {"casadi", "jax"}):
            raise AssertionError("restoration imported provider: " + fullname)
sys.meta_path.insert(0, NoGeneration())
path = Path(sys.argv[1])
project = fr.artifacts.read_project(path)
assert project.program.settings.dt == 0.02
assert fr.artifacts.read_program(path).program_key == project.program.program_key
assert fr.artifacts.open(path).describe().settings.integrator == "rk4"
subprocess.run(["cmake", "-S", str(path), "-B", str(path / "build")],
               check=True, capture_output=True)
subprocess.run(["cmake", "--build", str(path / "build"), "--parallel", "2"],
               check=True, capture_output=True)
exe = path / "build" / project.description.smoke_target
command = [str(exe)]
if project.description.cpp.constructor == "resource_path":
    command.append(str(project.artifact.file(fr.artifacts.ArtifactFile.NATIVE_RESOURCES)))
result = subprocess.run(command, check=True, capture_output=True, text=True)
values = {row.split()[0]: [float(v) for v in row.split()[1:]]
          for row in result.stdout.splitlines()}
assert abs(values["x_next"][0] - 1.52) < 1e-12, values
assert abs(values["y"][0] - 6.52) < 1e-12, values
"""
    subprocess.run(
        [sys.executable, "-c", script, str(moved)],
        check=True,
        capture_output=True,
        text=True,
    )
    # Build outputs must not enter the original generated closure.
    second = fr.artifacts.save(restored, output_dir=tmp_path / "after-build")
    assert not (second / "build").exists()
    assert fr.artifacts.read_project(second).description == expected


def test_px4_project_restores_current_paths_and_build_facts(tmp_path: Path) -> None:
    project = fr.projects.export(
        _program(),
        target=fr.targets.Px4Target(
            project_name="PX4 Plant", module_name="Control Model"
        ),
        output_dir=tmp_path / "old",
    )
    path = fr.artifacts.save(project, output_dir=tmp_path / "moved px4")
    shutil.rmtree(project.output_dir)
    restored = fr.artifacts.read_project(path)
    assert restored.description.name == "px4_plant"
    assert restored.description.module_name == "control_model"
    assert restored.description.module_target == "modules__control_model"
    assert restored.description.build_system == "px4"
    assert str(path) in restored.build_hint
    assert restored.description.entries["flow"].available
    np.testing.assert_array_equal(
        restored.program.initialization.vector("p"), [1.0, 2.0, 3.0, 4.0]
    )


@pytest.mark.parametrize(
    "damage",
    [
        "source",
        "missing",
        "inventory",
        "absolute_inventory",
        "version",
        "execution_version",
        "kind",
        "contract",
        "settings",
    ],
)
def test_project_restore_rejects_inconsistent_closure(
    tmp_path: Path, damage: str
) -> None:
    project = fr.projects.export(
        _program(), target=fr.targets.CppTarget(), output_dir=tmp_path / "project"
    )
    path = project.output_dir
    manifest_path = path / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if damage == "source":
        source = fr.artifacts.read_project(path).artifact.file(
            fr.artifacts.ArtifactFile.CPP_HEADER
        )
        source.write_text(source.read_text() + "\n// modified\n")
    elif damage == "missing":
        (path / "examples" / "smoke.cpp").unlink()
    elif damage in ("inventory", "absolute_inventory"):
        from fly_ruler_core.artifacts.store import _ArtifactStore

        inventory = project.artifact.file(fr.artifacts.ArtifactFile.PROJECT_INVENTORY)
        raw = json.loads(inventory.read_text())
        if damage == "inventory":
            raw["files"] = [
                entry for entry in raw["files"] if entry["path"] != "README.md"
            ]
        else:
            raw["files"][0]["path"] = str(path / raw["files"][0]["path"])
        inventory.write_text(json.dumps(raw))
        with pytest.raises(ValueError, match="inventory omits|must be relative"):
            _ArtifactStore(path).publish(
                path,
                kind="source-project",
                key=project.artifact.key,
                metadata=json.loads(project.artifact.manifest_path.read_bytes())[
                    "metadata"
                ],
                dependencies={},
                files=project.artifact.files,
            )
        return
    elif damage == "execution_version":
        manifest["metadata"]["execution"]["version"] = 999
    elif damage == "version":
        manifest["metadata"].pop("source_project_version")
    elif damage == "kind":
        manifest["metadata"]["target"] = "px4_module"
    elif damage == "contract":
        manifest["metadata"]["execution"]["program_key"] = "other-program"
    else:
        manifest["metadata"]["settings"]["dt"] = 0.04
    if damage != "inventory":
        manifest_path.write_text(json.dumps(manifest))
    with pytest.raises((ValueError, FileNotFoundError)):
        fr.artifacts.read_project(path)


def test_project_read_requires_project(
    tmp_path: Path,
) -> None:
    saved = fr.artifacts.save(_program(), output_dir=tmp_path / "program")
    with pytest.raises(ValueError, match="source-project"):
        fr.artifacts.read_project(saved)


def test_corrupt_project_copy_preserves_previous_delivery(tmp_path: Path) -> None:
    project = fr.projects.export(
        _program(), target=fr.targets.CppTarget(), output_dir=tmp_path / "original"
    )
    delivered = fr.artifacts.save(project, output_dir=tmp_path / "delivered")
    header = project.artifact.file(fr.artifacts.ArtifactFile.CPP_HEADER)
    header.write_text("// damaged")
    assert fr.artifacts.open(project.output_dir).topology()["name"] == "Portable"
    with pytest.raises(ValueError, match="checksum"):
        fr.artifacts.save(project, output_dir=delivered, overwrite=True)
    assert fr.artifacts.read_project(delivered).description == project.description

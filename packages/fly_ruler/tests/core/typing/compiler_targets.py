"""Static separation of model semantics, generated files and live runtimes."""

from collections.abc import Mapping
from pathlib import Path
from typing import assert_type

from fly_ruler_core import ModelSettings, artifacts, compiler, projects, targets
from fly_ruler_core import runtime as execution
from fly_ruler_core.artifacts import SourceProject
from fly_ruler_core.artifacts.target import TargetProgram
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.runtime.instance import CasadiModel
from fly_ruler_core.runtime.loading import LoadedRuntime


def check_pipeline_types(source: ModelDeclaration, path: Path) -> None:
    program = compiler.prepare(source, settings=ModelSettings(dt=0.02))
    assert_type(program, ModelProgram)
    generated = compiler.compile(program, target=targets.casadi)
    assert_type(generated, TargetProgram[CasadiModel])
    assert_type(artifacts.save(generated, output_dir=path), Path)
    assert_type(artifacts.read_program(path), ModelProgram)
    assert_type(execution.bind(artifacts.read_target(path)), LoadedRuntime)
    assert_type(artifacts.open(path).describe(), artifacts.DeploymentDescription)
    assert_type(artifacts.open(path).topology(), Mapping[str, object])
    assert_type(
        projects.export(program, target=targets.CppTarget(), output_dir=path),
        SourceProject,
    )
    assert_type(artifacts.read_project(path), SourceProject)
    project = artifacts.read_project(path)
    assert_type(artifacts.save(project, output_dir=path), Path)
    assert_type(project.program, ModelProgram)
    runtime = execution.bind(generated)
    if isinstance(runtime, CasadiModel):
        assert_type(runtime.target_program, TargetProgram[CasadiModel])
        assert_type(runtime.program, ModelProgram)

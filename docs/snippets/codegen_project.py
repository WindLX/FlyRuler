from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
from fly_ruler_core.codegen import CppProjectCodegenSpec, codegen


@fr.system
def GainSystem():
    command = fr.input("command", (1,))
    fr.export(response=2.0 * command)


model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.casadi, integrator="rk4", dt=0.01)
).compile(GainSystem(name="Root"))

with TemporaryDirectory() as directory:
    project = codegen(
        model,
        CppProjectCodegenSpec(output_dir=Path(directory)),
    )
    assert project.artifact is not None
    assert (project.output_dir / "CMakeLists.txt").is_file()

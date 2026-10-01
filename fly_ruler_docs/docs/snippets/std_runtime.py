from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

import fly_ruler_core as fr
from fly_ruler_std.blocks.continous import StateSpace, StateSpaceConfig
from fly_ruler_std.runtime import Recorder


@fr.system
def PlantSystem():
    command = fr.input("command", (1,))
    plant = StateSpace(StateSpaceConfig(xdim=1, udim=1, ydim=1), name="plant")
    command >> plant.u
    fr.export(position=plant.y)


model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="euler", dt=0.1)
).compile(PlantSystem(name="Root"))

x = model.x.build({"Root.plant::x": np.array([1.0])})
xd = model.xd.build()
u = model.u.build({"Root::command": np.array([0.0])})
p = model.p.build(
    {
        "Root.plant::A": np.array([[0.0]]),
        "Root.plant::B": np.array([[1.0]]),
        "Root.plant::C": np.array([[1.0]]),
        "Root.plant::D": np.array([[0.0]]),
    }
)

with TemporaryDirectory() as directory:
    recorder = Recorder(model, Path(directory))
    x, xd, y, effects = model.discrete_fn(0.0, x, xd, u, p)
    recorder.record(step=0, time=0.0, x=x, xd=xd, y=y, u=u, p=p, effect=effects)
    recorder.save("plant")
    assert (Path(directory) / "plant.parquet").is_file()

import fly_ruler_core as fr
import numpy as np
from fly_ruler_rl import NumpyEnv
from fly_ruler_std.blocks.continous import StateSpace, StateSpaceConfig


@fr.system
def Plant() -> None:
    command = fr.input("command", (1,))
    plant = StateSpace(StateSpaceConfig(xdim=2, udim=1, ydim=1), name="plant")
    command >> plant.u
    fr.export(position=plant.y)


model = fr.Compiler(fr.CompilerSpec(backend=fr.backends.numpy, dt=0.01)).compile(
    Plant(name="Root")
)
p = model.p.build(
    {
        "Root.plant::A": np.array([[0.0, 1.0], [-4.0, -1.2]]),
        "Root.plant::B": np.array([[0.0], [1.0]]),
        "Root.plant::C": np.array([[1.0, 0.0]]),
        "Root.plant::D": np.array([[0.0]]),
    }
)
env = NumpyEnv(model)
state = env.reset(p=p)
next_state, info = env.step(state, np.array([0.5]))
assert next_state.step_count.item() == 1
assert next_state.x.shape == (2,)
assert info["effects"] is next_state.effects

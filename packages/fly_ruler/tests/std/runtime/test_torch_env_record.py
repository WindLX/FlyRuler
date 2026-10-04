"""Tensor 环境的多步梯度以及标准记录回读。"""

from __future__ import annotations

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_std.runtime.env import TorchEnv, TorchVectorizedEnv
from fly_ruler_std.runtime.record import Loader, Recorder

torch = pytest.importorskip("torch")


@fr.block
def TensorPlant() -> None:
    x = fr.state("x", 1, default=[1.0])
    count = fr.dstate("count", 1, default=[0.0])
    u = fr.input("u", 1)
    gain = fr.param("gain", default=2.0)
    fr.dynamics({x: gain * u})
    fr.next_step({count: count + 1})
    fr.output("y", x + count)


@fr.system
def TensorSystem() -> None:
    u = fr.input("u", 1)
    plant = TensorPlant("plant")
    u >> plant.u
    fr.export(value=plant.y)


@pytest.mark.parametrize("batch_size", [None, 1, 3])
def test_environment_keeps_multistep_gradients_and_records_time(
    tmp_path: Path, batch_size: int | None
) -> None:
    model = fr.Compiler(
        fr.CompilerSpec(dt=0.1, integrator="rk4", cache_policy="off")
    ).compile(
        TensorSystem.build("Root"), target=fr.targets.TorchTarget(dtype="float64")
    )
    command = torch.tensor([3.0], dtype=torch.float64, requires_grad=True)
    env: TorchEnv | TorchVectorizedEnv
    record_model: fr.TorchModel | fr.BatchModel[fr.TorchArray]
    if batch_size is None:
        env = TorchEnv(model)
        record_model = model
    else:
        env = TorchVectorizedEnv(model, batch_size)
        record_model = model.batched(batch_size=batch_size)
    state = env.reset()
    for _ in range(3):
        state, _ = env.step(state, command)
    state.x.sum().backward()
    torch.testing.assert_close(
        command.grad, torch.tensor([0.6 * (batch_size or 1)], dtype=torch.float64)
    )
    np.testing.assert_allclose(model.to_numpy(state.x), 2.8, atol=1e-12)
    np.testing.assert_allclose(model.to_numpy(state.xd), 3.0, atol=1e-12)
    recorder = Recorder(record_model, tmp_path)
    if batch_size is None:
        recorder.record(
            step=3,
            time=float(state.t),
            x=state.x,
            xd=state.xd,
            u=state.u,
            p=state.p,
            y=state.y,
        )
    else:
        recorder.record_batch(
            times=torch.tensor([0.3], dtype=torch.float64),
            x=state.x[:, None, :],
            xd=state.xd[:, None, :],
            y=state.y[:, None, :],
            u=state.u.reshape(1, 1, -1).expand(batch_size, 1, -1),
            p=state.p,
        )
    recorder.save("tensor")
    loader = Loader(tmp_path, filename="tensor", model=record_model)
    for row in range(batch_size or 1):
        np.testing.assert_allclose(
            loader.get_dataframe(batch_id=row)["time"].to_numpy(), [0.3], atol=1e-12
        )
        np.testing.assert_allclose(
            loader.get_x("Root.plant::x", batch_id=row), [[2.8]], atol=1e-12
        )
        np.testing.assert_allclose(
            loader.get_xd("Root.plant::count", batch_id=row), [[3.0]]
        )
        np.testing.assert_allclose(loader.get_u("Root::u", batch_id=row), [[3.0]])
        np.testing.assert_allclose(
            loader.get_p("Root.plant::gain", batch_id=row), [[2.0]]
        )
        np.testing.assert_allclose(
            loader.get_y("Root::value", batch_id=row), [[4.8]], atol=1e-12
        )
    assert state.x.requires_grad

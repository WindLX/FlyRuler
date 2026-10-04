"""可微 PyTorch 模型与固定批量视图。

运行：`python packages/fly_ruler/examples/core/torch_backend.py`

该示例需要安装 `fly-ruler[torch]`。同一个标量编译模型可建立批量视图，
模型输入与批量输出保留 PyTorch 梯度；只有 `to_numpy` 会显式转换到主机。
"""

from __future__ import annotations

import fly_ruler_core as fr
import torch


@fr.block
def FirstOrderPlant() -> None:
    command = fr.input("command", (1,))
    position = fr.state("position", (1,))
    fr.dynamics({position: command - position})
    fr.output("position", position)


@fr.system
def FirstOrderSystem() -> None:
    command = fr.input("command", (1,))
    plant = FirstOrderPlant("plant")
    command >> plant.command
    fr.export(position=plant.position)


def run() -> None:
    """Compile a differentiable model and evaluate three independent inputs."""
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        FirstOrderSystem.build("Root"),
        target=fr.targets.TorchTarget(dtype="float64"),
    )
    batch = model.batched(batch_size=3)
    command = torch.tensor([[1.0], [2.0], [3.0]], dtype=torch.float64)
    command.requires_grad_()
    result = batch.continuous_fn(
        torch.zeros((3, 1), dtype=torch.float64),
        batch.x.build(),
        batch.xd.build(),
        batch.u.build({"Root::command": command}),
        batch.p.build(),
    )
    (gradient,) = torch.autograd.grad(result.xdot.sum(), command)
    print("position rate:", model.to_numpy(result.xdot).reshape(-1).tolist())
    print("command gradient:", gradient.reshape(-1).tolist())


if __name__ == "__main__":
    run()

"""fr_evtol 系统装配的编译与步进回归测试。"""

from __future__ import annotations

from typing import Any

import numpy as np
from fly_ruler_core import ModelSettings, compiler, runtime, targets
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_core.runtime.instance import RuntimeInstance

from fr_evtol.config import eVTOLConfig
from fr_evtol.system import eVTOLSystem

_DT = 0.01
_STEPS = 5


def _compile(config: eVTOLConfig) -> RuntimeInstance[Any]:
    """编译顶层 `eVTOLSystem`，确保每个块输入都有来源连接。"""
    builder = eVTOLSystem.build("Root", config)
    if not isinstance(builder, ModelDeclaration):
        raise TypeError("eVTOLSystem 应返回顶层 ModelDeclaration")
    return runtime.bind(
        compiler.compile(
            compiler.prepare(builder, settings=ModelSettings(integrator="rk4", dt=_DT)),
            target=targets.numpy,
        )
    )


def _initial_state(model: RuntimeInstance[Any], config: eVTOLConfig) -> np.ndarray:
    """按配置初值构造刚体状态，`quat` 必须是合法的单位四元数。"""
    return np.asarray(
        model.x.build(
            {
                "Root.eom::pos_ned": np.asarray(config.initial.pos_ned),
                "Root.eom::vel_body": np.asarray(config.initial.vel_body),
                "Root.eom::quat": np.asarray(config.initial.quat),
                "Root.eom::omega_body": np.asarray(config.initial.omega_body),
            }
        ),
        dtype=float,
    )


def test_system_compiles_with_every_block_input_connected() -> None:
    """回归：块输入缺来源时编译报 `unconnected_block_input`，补全后通过。"""
    model = _compile(eVTOLConfig.default())

    assert list(model.u.keys) == ["Root::force_body", "Root::moment_body", "Root::u"]
    assert model.n_x == 17


def test_system_runs_steps_with_actuator_and_body_loads() -> None:
    """回归：`u` 驱动执行机构、机体力矩驱动刚体，连续步进不发散。"""
    config = eVTOLConfig.default()
    model = _compile(config)
    state = _initial_state(model, config)
    dstate = model.xd.build()
    params = model.p.default()
    command = np.asarray(config.initial.control)
    inputs = model.u.build(
        {
            "Root::u": command,
            # FRD 的 -z 指向上方，取 -m*g 抵消重力。
            "Root::force_body": np.array([0.0, 0.0, -config.constants.mass * 9.8]),
            "Root::moment_body": np.zeros(3),
        }
    )

    for _ in range(_STEPS):
        state, dstate, outputs, _effects = model.discrete_fn(
            0.0, state, dstate, inputs, params
        )

    signals = model.y.read(outputs, by="path")
    assert np.all(np.isfinite(state))
    quat_norm = float(np.linalg.norm(signals["Root::quat"]))
    np.testing.assert_allclose(quat_norm, 1.0, atol=1.0e-12)
    # 净向上力 => NED 高度下降（z 变负），机体系速度 z 变负。
    assert signals["Root::pos_ned"][2] < 0.0
    assert signals["Root::vel_body"][2] < 0.0
    # 执行机构位置从 0 开始跟随指令，说明 `u` 确实连到了 `actuator.command`。
    assert 0.0 < signals["Root::control_actual"][0] <= command[0]

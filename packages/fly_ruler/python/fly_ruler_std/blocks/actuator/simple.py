"""一阶作动器 Block 及其配置。"""

from __future__ import annotations

from fly_ruler_core import api as fr
from pydantic import BaseModel, Field, model_validator

_NO_LIMIT = 1.0e12


def _filled(size: int, value: float) -> list[float]:
    """创建独立的逐通道默认标量列表，用于执行机构初值或参数。"""
    return [value] * size


class SimpleActuatorConfig(BaseModel):
    """一阶作动器的编译期配置。"""

    adim: int = Field(default=1, gt=0, description="Actuator dimension")
    """作动器维数，必须为正整数。"""
    is_trim: bool = Field(
        default=False, description="Whether the actuator is in trimmed mode"
    )
    """是否为配平模式，为 `True` 时跳过位置与速率限幅。"""
    expose_params: bool = Field(
        default=True,
        description="Declare gains and limits as runtime parameters",
    )
    """是否把增益与限幅声明为运行时可调参数。"""
    gain: list[float] | None = Field(
        default=None, description="Actuator gain (overrides default)"
    )
    """作动器增益向量，为 `None` 时取全 1 默认值。"""
    rate_limit: list[float] | None = Field(
        default=None, description="Actuator rate limit (overrides default)"
    )
    """作动器速率上限向量，为 `None` 时取无穷大。"""
    position_lower: list[float] | None = Field(
        default=None, description="Actuator position lower limit"
    )
    """作动器位置下限向量，为 `None` 时取负无穷大。"""
    position_upper: list[float] | None = Field(
        default=None, description="Actuator position upper limit"
    )
    """作动器位置上限向量，为 `None` 时取正无穷大。"""
    initial_position: list[float] | None = Field(
        default=None, description="Initial actuator position"
    )
    """作动器初始位置向量，为 `None` 时取 0。"""

    @model_validator(mode="after")
    def _validate_initial_position_shape(self) -> "SimpleActuatorConfig":
        """确保初始位置与作动器通道数一致。"""
        if (
            self.initial_position is not None
            and len(self.initial_position) != self.adim
        ):
            raise ValueError("initial_position length must match adim")
        return self


_DEFAULT_SIMPLE_ACTUATOR_CONFIG = SimpleActuatorConfig()


@fr.block(config=SimpleActuatorConfig)
def SimpleActuator(cfg: SimpleActuatorConfig = _DEFAULT_SIMPLE_ACTUATOR_CONFIG) -> None:
    """构造带可选速率与位置限幅的一阶作动器。

    Args:
        cfg: 作动器配置，给出维数、增益、限幅与初始位置。

    Note:
        状态 `position` 的导数为 `gain * (command - position)`，输入
        `command` 为指令，输出 `position_out` 为当前位置。`cfg.is_trim`
        为 `True` 时跳过位置与速率限幅；`cfg.expose_params` 为 `True`
        时把增益与限幅声明为运行时参数，否则编译为常量。`initial_position`
        是连续状态 `position` 的声明默认值：`model.x.build()` 使用它，显式
        提供状态值时则以调用方值为准；它不会在运行时重置状态。

    Examples:
        ```python
        @fr.system
        def Sys():
            command = fr.input("command", (1,))
            actuator = SimpleActuator("actuator", SimpleActuatorConfig(adim=1))
            command >> actuator.command
            fr.export(position=actuator.position_out)
        ```
    """

    m = fr.math
    command = fr.input("command", (cfg.adim,), description="Actuator command")
    initial_default = (
        cfg.initial_position
        if cfg.initial_position is not None
        else _filled(cfg.adim, 0.0)
    )
    position = fr.state(
        "position",
        (cfg.adim,),
        default=initial_default,
        description="Actuator position state",
    )
    gain_default = cfg.gain if cfg.gain is not None else _filled(cfg.adim, 1.0)
    rate_limit_default = (
        cfg.rate_limit if cfg.rate_limit is not None else _filled(cfg.adim, _NO_LIMIT)
    )
    lower_default = (
        cfg.position_lower
        if cfg.position_lower is not None
        else _filled(cfg.adim, -_NO_LIMIT)
    )
    upper_default = (
        cfg.position_upper
        if cfg.position_upper is not None
        else _filled(cfg.adim, _NO_LIMIT)
    )
    if cfg.expose_params:
        gain = fr.param(
            "gain",
            (cfg.adim,),
            default=gain_default,
            description="Actuator gain",
        )
        rate_limit = fr.param(
            "rate_limit",
            (cfg.adim,),
            default=rate_limit_default,
            description="Actuator rate limit",
        )
        position_lower = fr.param(
            "position_lower",
            (cfg.adim,),
            default=lower_default,
            description="Actuator position lower limit",
        )
        position_upper = fr.param(
            "position_upper",
            (cfg.adim,),
            default=upper_default,
            description="Actuator position upper limit",
        )
    else:
        gain = m.vector(gain_default)
        rate_limit = m.vector(rate_limit_default)
        position_lower = m.vector(lower_default)
        position_upper = m.vector(upper_default)

    clipped_command = (
        command if cfg.is_trim else m.clip(command, position_lower, position_upper)
    )
    dpos = gain * (clipped_command - position)
    dpos = dpos if cfg.is_trim else m.clip(dpos, -rate_limit, rate_limit)

    fr.output(
        "position_out", position, dim=(cfg.adim,), description="Actuator position"
    )
    fr.dynamics({position: dpos})
    if not cfg.is_trim:
        fr.constrain({position: m.clip(position, position_lower, position_upper)})

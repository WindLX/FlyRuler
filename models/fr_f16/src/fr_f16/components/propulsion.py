"""F-16 轴向推力与局部扰动配置。"""

import fly_ruler_core as fr
from pydantic import BaseModel, ConfigDict, Field

__all__ = ["F16PropulsionConfig", "F16Propulsion"]


class F16PropulsionConfig(BaseModel):
    """轴向推力载荷的相对扰动上界。

    每个不确定度 ``delta`` 都以 ``1 + delta`` 缩放标称量，编译后的模型把
    输入对称裁剪到 ``relative_limit``。

    Attributes:
        relative_limit: 相对扰动上界，取值范围 0~0.5 且须为正。
    """

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    """冻结推力参数并拒绝未知字段。"""

    relative_limit: float = Field(default=0.5, gt=0.0, le=0.5)


@fr.block(config=F16PropulsionConfig)
def F16Propulsion(cfg: F16PropulsionConfig) -> None:
    """把执行机构推力转换为 FRD +X 方向力。

    pyf16 植物直接给出推力而不建模发动机转子动力学，因此 ``thrust_unc``
    表示执行机构状态下游的有界相对推力误差。

    Args:
        cfg: 不确定度配置，提供相对扰动上界。
    """

    thrust = fr.input("thrust", (1,), unit="N", description="Actuator thrust state")
    thrust_unc = fr.math.clip(
        fr.param(
            "thrust_unc",
            (1,),
            default=[0.0],
            description="Relative delivered-thrust uncertainty",
        ),
        -cfg.relative_limit,
        cfg.relative_limit,
    )
    fr.output(
        "force_body",
        fr.math.vector([thrust[0] * (1.0 + thrust_unc[0]), 0.0, 0.0]),
        dim=(3,),
        unit="N",
        description="Propulsion force in FRD body axes",
    )

    fr.effect(
        "force_body",
        fr.math.vector([thrust[0] * (1.0 + thrust_unc[0]), 0.0, 0.0]),
        unit="N",
        description="实际轴向推力",
    )

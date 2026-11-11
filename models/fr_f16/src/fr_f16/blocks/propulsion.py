"""带运行时不确定度的简化 F-16 轴向推力载荷。"""

from fly_ruler_core import api as fr

from fr_f16.config import F16UncertaintyConfig


@fr.block(config=F16UncertaintyConfig)
def F16Propulsion(cfg: F16UncertaintyConfig) -> None:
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

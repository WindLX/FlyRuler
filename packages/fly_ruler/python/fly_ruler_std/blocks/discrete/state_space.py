"""直接消费离散矩阵的普通离散状态空间 Block。"""

from fly_ruler_core import api as fr

from fly_ruler_std.blocks.continous.state_space import (
    StateSpaceConfig,
    _state_space_matrices,
)

_DEFAULT_STATE_SPACE_CONFIG = StateSpaceConfig()


@fr.block(config=StateSpaceConfig)
def StateSpace(cfg: StateSpaceConfig = _DEFAULT_STATE_SPACE_CONFIG) -> None:
    """构造离散 SS：x[k+1]=A*x[k]+B*u[k]，y[k]=C*x[k]+D*u[k]。

    Args:
        cfg: 与连续版共享配置类型，但 A/B 必须已经是离散矩阵。
            可使用原 dense 运行参数，或配置中的固定矩阵与 sparse。

    Note:
        状态位于 model.xd，默认零初值，完整路径为实例路径加 state_name。
        u:(m,)，y:(p,)，x_out:(n,) 读取当前离散状态，单位与状态相同。
        不声明连续状态。A/B/C/D 参数默认依次为零矩阵、
        零矩阵、矩形单位阵和零矩阵；固定矩阵不占 model.p。
        使用 sample_at="start" 计算步初更新候选，每次 discrete_fn 提交一次。
        continuous_fn 不推进状态；discrete_fn 返回 xd_next，同时 y 读取
        提交前的旧状态，不能把它当作 y[k+1]。若混合模型的输入随连续状态
        变化，返回 y 使用积分端点输入与旧离散状态。x_out 也读取提交前
        的旧离散状态；下一状态以 xd_next 为准。调用方须接住 xd_next。
        采样步长由调用方和 ModelSettings 管理，Block 不乘 dt 或自动 c2d。
    """
    x = fr.dstate(
        cfg.state_name,
        (cfg.xdim,),
        unit=cfg.x_unit,
        description="Discrete system state",
    )
    u = fr.input("u", (cfg.udim,), unit=cfg.u_unit, description="Control input")
    A, B, C, D = _state_space_matrices(cfg)
    fr.output(
        "x_out",
        x,
        dim=(cfg.xdim,),
        unit=cfg.x_unit,
        description="Current discrete state before commit",
    )
    fr.output(
        "y",
        C @ x + D @ u,
        dim=(cfg.ydim,),
        unit=cfg.y_unit,
        description="Output from current discrete state",
    )
    fr.next_step({x: A @ x + B @ u}, sample_at="start")

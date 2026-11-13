"""仅通过 rho 输入调度、直接消费离散节点表的 LPV Block。"""

from fly_ruler_core import api as fr

from fly_ruler_std.blocks.continous.lpv_state_space import (
    LPVStateSpaceConfig,
    _lpv_matrices,
)


@fr.block(config=LPVStateSpaceConfig)
def LPVStateSpace(cfg: LPVStateSpaceConfig) -> None:
    """构造离散 LPV：x[k+1]=Ad(rho[k])*x[k]+Bd(rho[k])*u[k]。

    Args:
        cfg: 与连续 LPV 共享配置类型；A/B 字段填入已离散的 Ad/Bd 节点表，
            C/D 为输出节点表。sparse、插值、边界与元数据均在配置中。

    Note:
        输入 u:(m,) 和 rho:(网格轴数,)，输出 y:(p,) 与 x_out:(n,)。
        状态位于 model.xd；x_out 单位与状态相同。
        输出 y=C(rho)*x+D(rho)*u 使用提交前的旧离散状态。
        sample_at="start" 在步初冻结更新候选的查询与输入，discrete_fn
        提交一次并返回 xd_next；返回 y 不是提交后端点输出。
        x_out 也读取提交前旧状态，可用于用户外部计算 rho(x_out)。
        混合模型中若外部 rho/u 随连续状态变化，返回 y 使用积分端点的
        rho/u，但仍使用旧离散状态。continuous_fn 不提交状态。
        不声明连续状态或矩阵运行参数，默认状态初值为零，可用 xd.build 覆盖。
        Block 只接受 cfg，无调度回调或内部 rho(x) helper，不自动离散化。
        dt 由调用方和 ModelSettings 管理，必须与外部准备离散矩阵的步长一致。
    """
    n, m, p = cfg.A.shape[-1], cfg.B.shape[-1], cfg.C.shape[-2]
    x = fr.dstate(
        cfg.state_name, (n,), unit=cfg.x_unit, description="Discrete LPV system state"
    )
    u = fr.input("u", (m,), unit=cfg.u_unit, description="Control input")
    rho = fr.input(
        "rho",
        (len(cfg.grids),),
        unit=cfg.rho_unit,
        description="External scheduling coordinates in grid-axis order",
    )
    A, B, C, D = _lpv_matrices(cfg, rho)
    fr.output(
        "x_out",
        x,
        dim=(n,),
        unit=cfg.x_unit,
        description="Current discrete state before commit",
    )
    fr.output(
        "y",
        C @ x + D @ u,
        dim=(p,),
        unit=cfg.y_unit,
        description="Output from current discrete LPV state",
    )
    fr.next_step({x: A @ x + B @ u}, sample_at="start")

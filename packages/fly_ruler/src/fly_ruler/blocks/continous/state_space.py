from typing import Type

import numpy as np
from pydantic import Field

from fly_ruler.core import MathBackend, Mou, Block, BlockDefinition, BlockConfig
from ..register import register


class _StateSpaceConfig(BlockConfig):
    xdim: int = Field(..., gt=0, description="Dimension of state vector")
    udim: int = Field(..., gt=0, description="Dimension of input vector")
    ydim: int = Field(..., gt=0, description="Dimension of output vector")


@register(category="Continuous Systems")
class StateSpace(Block[Mou, _StateSpaceConfig]):
    """
    状态空间模型 Block。
    支持线性和非线性系统的状态更新和输出计算。
    """

    Config: Type = _StateSpaceConfig

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        name: str = "state_space",
        *,
        config: _StateSpaceConfig,
    ):
        super().__init__(backend, name, is_direct_feedthrough=False, config=config)

    @classmethod
    def define(cls, config: _StateSpaceConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input("u", shape=(config.udim,), desc="Control input")
            .declare_output("y", shape=(config.ydim,), desc="System output")
            .declare_state("x", shape=(config.xdim,), desc="System state")
            .declare_param("A", shape=(config.xdim, config.xdim), desc="State matrix")
            .declare_param("B", shape=(config.xdim, config.udim), desc="Input matrix")
            .declare_param("C", shape=(config.ydim, config.xdim), desc="Output matrix")
            .declare_param(
                "D", shape=(config.ydim, config.udim), desc="Feedthrough matrix"
            )
            .declare_param(
                "initial_state",
                shape=(config.xdim,),
                default=np.zeros((config.xdim,)),
                desc="Initial state value",
            )
        )
        return bd

    def initialize(self, p: dict[str, Mou]) -> dict[str, dict[str, Mou]]:
        init_x = p["initial_state"]
        return {"x": {"x": init_x}}

    def compute_derivatives(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
        A = p["A"]
        B = p["B"]
        val_x = x["x"]
        val_u = u["u"]

        dx = A @ val_x + B @ val_u
        return {"x": dx}

    def compute_outputs(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
        C = p["C"]
        D = p["D"]
        val_x = x["x"]
        val_u = u["u"]

        y = C @ val_x + D @ val_u
        return {"y": y}

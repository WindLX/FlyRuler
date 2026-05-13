from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from ..basic import Dimension, DType, ManifoldType


class PortSpecBase(BaseModel):
    """描述一个输入或输出端口的元数据"""

    name: str
    dim: Dimension
    dtype: DType = "Float"
    description: str = ""
    unit: str = ""


class InputSpec(PortSpecBase):
    """描述一个输入端口的元数据"""

    ...


class OutputSpec(PortSpecBase):
    """描述一个输出端口的元数据

    source: "state" 表示该输出可直接从状态恢复（不依赖当前输入）。
            "input" 表示该输出依赖当前输入，需要在前向传播阶段计算。
    """

    source: Literal["state", "input"] = "input"


class StateSpec(PortSpecBase):
    """描述一个状态变量 (State) 的元数据"""

    manifold: ManifoldType = "Euclidean"


class DiscreteStateSpec(PortSpecBase):
    """描述一个离散状态变量 (Discrete State) 的元数据"""

    ...


class ParamSpec(PortSpecBase):
    """描述一个静态参数 (Parameter) 的元数据"""

    default: Any | None = None


class SystemProxySpec(PortSpecBase):
    """描述一个系统代理端口的元数据"""

    target_port_path: str

    @staticmethod
    def from_target_port(
        spec: PortSpecBase,
        target_port_path: str,
    ) -> SystemProxySpec:
        return SystemProxySpec(
            name=spec.name,
            dim=spec.dim,
            dtype=spec.dtype,
            description=spec.description,
            unit=spec.unit,
            target_port_path=target_port_path,
        )


class BlockConfig(BaseModel):
    """Block 配置基类"""

    model_config = ConfigDict(arbitrary_types_allowed=True)


class BlockDefinition(BaseModel):
    inputs: dict[str, InputSpec] = {}
    outputs: dict[str, OutputSpec] = {}
    states: dict[str, StateSpec] = {}
    discrete_states: dict[str, DiscreteStateSpec] = {}
    params: dict[str, ParamSpec] = {}

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def declare_input(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
    ) -> "BlockDefinition":
        self.inputs[name] = InputSpec(
            name=name, dim=dim, dtype=dtype, unit=unit, description=desc
        )

        return self

    def declare_output(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
        source: Literal["state", "input"] = "input",
    ) -> "BlockDefinition":
        self.outputs[name] = OutputSpec(
            name=name, dim=dim, dtype=dtype, unit=unit, description=desc, source=source
        )

        return self

    def declare_state(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
        manifold: ManifoldType = "Euclidean",
    ) -> "BlockDefinition":
        self.states[name] = StateSpec(
            name=name,
            dim=dim,
            dtype=dtype,
            unit=unit,
            description=desc,
            manifold=manifold,
        )

        return self

    def declare_discrete_state(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
    ) -> "BlockDefinition":
        self.discrete_states[name] = DiscreteStateSpec(
            name=name, dim=dim, dtype=dtype, unit=unit, description=desc
        )

        return self

    def declare_param(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
        default: Any | None = None,
    ) -> "BlockDefinition":
        self.params[name] = ParamSpec(
            name=name,
            dim=dim,
            dtype=dtype,
            unit=unit,
            description=desc,
            default=default,
        )

        return self

    @property
    def doc(self) -> str:
        doc_str = "Block Definition:\n"

        if self.inputs:
            doc_str += "Inputs:\n"
            for input_spec in self.inputs.values():
                doc_str += (
                    f"  - {input_spec.name} "
                    f"(dim={input_spec.dim}, dtype={input_spec.dtype}): "
                    f"{input_spec.description}\n"
                )

        if self.outputs:
            doc_str += "Outputs:\n"
            for output_spec in self.outputs.values():
                doc_str += (
                    f"  - {output_spec.name} "
                    f"(dim={output_spec.dim}, dtype={output_spec.dtype}): "
                    f"{output_spec.description}\n"
                )

        if self.states:
            doc_str += "States:\n"
            for state_spec in self.states.values():
                doc_str += (
                    f"  - {state_spec.name} "
                    f"(dim={state_spec.dim}, dtype={state_spec.dtype}, "
                    f"manifold={state_spec.manifold}): "
                    f"{state_spec.description}\n"
                )

        if self.discrete_states:
            doc_str += "Discrete States:\n"
            for dspec in self.discrete_states.values():
                doc_str += (
                    f"  - {dspec.name} "
                    f"(dim={dspec.dim}, dtype={dspec.dtype}): "
                    f"{dspec.description}\n"
                )

        if self.params:
            doc_str += "Parameters:\n"
            for param_spec in self.params.values():
                doc_str += (
                    f"  - {param_spec.name} "
                    f"(dim={param_spec.dim}, dtype={param_spec.dtype}): "
                    f"{param_spec.description}\n"
                )

        return doc_str

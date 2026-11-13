"""CasADi Block 表示选择；不改变调用方的 SX/MX 变量视图。"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal, cast

__all__ = ["CasadiOptions", "CompileOptions"]


_POLICY_VERSION = 1


@dataclass(frozen=True)
class CasadiOptions:
    """控制编译器从原 IR 生成的 Block 函数表示。

    Args:
        block_mode: auto 保留矩阵等结构，只把预算内的纯标量 Block 编为 SX。
            mx/sx 强制所有参与执行的 Block 使用相应表示。
        overrides: 完整 Block 实例路径到 mx/sx 的精确覆盖；优先于 block_mode。
            不接受 System 路径、通配符或子树继承。
    """

    block_mode: Literal["auto", "mx", "sx"] = "auto"
    """Block 默认策略；整机和共享积分装配始终使用 MX。"""
    overrides: Mapping[str, Literal["mx", "sx"]] = field(default_factory=dict)
    """精确、大小写敏感的 Block 路径覆盖，构造时复制为不可变映射。"""

    def __post_init__(self) -> None:
        """验证默认表示和完整 Block 路径覆盖，并复制为只读映射。"""
        if self.block_mode not in ("auto", "mx", "sx"):
            raise ValueError("CasadiOptions.block_mode must be 'auto', 'mx' or 'sx'")
        copied = dict(self.overrides)
        for path, mode in copied.items():
            if not isinstance(path, str) or not path or any(c in path for c in "*?[]"):
                raise ValueError(f"Expected an exact Block path, got {path!r}")
            if mode not in ("mx", "sx"):
                raise ValueError(
                    f"CasadiOptions override {path!r} must be 'mx' or 'sx'"
                )
        object.__setattr__(self, "overrides", MappingProxyType(copied))

    def _metadata(self) -> dict[str, object]:
        """按稳定路径顺序投影表示请求和策略版本，不把默认 auto 当作实际决策。"""
        return {
            "block_mode": self.block_mode,
            "overrides": dict(sorted(self.overrides.items())),
            "policy_version": _POLICY_VERSION,
        }


def _restore_options(metadata: Mapping[str, object]) -> CasadiOptions:
    """从保存元数据恢复受支持的 CasADi 表示请求；字段缺失使用明确的默认策略。"""
    raw = metadata.get("casadi_options")
    if raw is None:
        return CasadiOptions()
    if not isinstance(raw, dict):
        raise ValueError("Artifact has invalid CasADi options")
    mode = raw.get("block_mode")
    overrides = raw.get("overrides")
    if mode not in ("auto", "mx", "sx") or not isinstance(overrides, dict):
        raise ValueError("Artifact has invalid CasADi Block policy")
    return CasadiOptions(
        cast(Literal["auto", "mx", "sx"], mode),
        cast(dict[str, Literal["mx", "sx"]], overrides),
    )


@dataclass(frozen=True)
class CompileOptions:
    """目标代码生成选择；不改变已准备模型的数值设置。"""

    prune_unused: bool = True
    """是否移除不参与公开执行结果的计算。"""
    casadi: CasadiOptions = field(default_factory=CasadiOptions)
    """CasADi目标的Block表示选择。"""

    def __post_init__(self) -> None:
        """要求显式布尔裁切选择和 CasadiOptions 对象，不隐式解释字符串或字典。"""
        if not isinstance(self.prune_unused, bool):
            raise TypeError("CompileOptions.prune_unused must be bool")
        if not isinstance(self.casadi, CasadiOptions):
            raise TypeError("CompileOptions.casadi must be CasadiOptions")

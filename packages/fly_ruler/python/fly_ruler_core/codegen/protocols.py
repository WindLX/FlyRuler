"""目标文件生成协议；不依赖编译器编排或执行提供者。"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from fly_ruler_core.artifacts.types import ArtifactDraft
    from fly_ruler_core.model.program import ModelProgram

    from .options import CompileOptions

__all__ = ["BackendGenerator"]


class BackendGenerator(Protocol):
    """从模型事实生成尚未提交的文件草稿。"""

    def emit(
        self, program: ModelProgram, stage: Path, *, options: CompileOptions
    ) -> ArtifactDraft:
        """在指定暂存目录中生成目标文件。

        Args:
            program: 已准备的模型事实、program.resources及其统一只读资产。
            stage: 由产物发布层提供的暂存目录。
            options: 生成选项，包含依赖裁切策略。

        Returns:
            文件角色、生成元数据和可选诊断组成的草稿。metadata.execution
            关联 program_key，包含五类实际入口的可用性、参数、形状和时间语义。
        """
        ...

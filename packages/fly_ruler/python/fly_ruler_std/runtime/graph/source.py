"""统一模型与磁盘输入，启动时创建固定的 JSON 快照。"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Protocol

from fly_ruler_core import artifacts
from fly_ruler_core.artifacts.target import TargetProgram
from fly_ruler_core.model.program import ModelProgram


class InspectableModel(Protocol):
    """编译模型和批量模型已有的只读检查入口。"""

    @property
    def program(self) -> ModelProgram:
        """提供用于只读拓扑投影的后端无关模型程序，不触发重新编译。"""
        ...


type GraphSource = InspectableModel | ModelProgram | TargetProgram[object] | str | Path


def _snapshot(source: GraphSource) -> bytes:
    """解析明确输入并序列化一次；不持有原模型或监视源文件。"""
    if isinstance(source, ModelProgram):
        return json.dumps(dict(source.system_ir), ensure_ascii=False).encode()
    if isinstance(source, TargetProgram):
        return json.dumps(dict(source.program.system_ir), ensure_ascii=False).encode()
    if not isinstance(source, str | Path):
        return json.dumps(dict(source.program.system_ir), ensure_ascii=False).encode()
    selected = Path(source).expanduser().resolve()
    if selected.is_dir() and not (selected / "manifest.json").is_file():
        # 只探测清单索引；一旦选中，拓扑损坏应报错，不回退到旧模型。
        for path in sorted(
            selected.rglob("manifest.json"),
            key=lambda path: (path.stat().st_mtime_ns, str(path)),
            reverse=True,
        ):
            try:
                reader = artifacts.open(path)
            except ValueError:
                continue
            break
        else:
            raise FileNotFoundError(f"No supported FlyRuler artifact under {selected}")
    else:
        reader = artifacts.open(selected)
    logging.getLogger(__name__).info("Graph artifact: %s", reader.path)
    return json.dumps(dict(reader.topology()), ensure_ascii=False).encode()

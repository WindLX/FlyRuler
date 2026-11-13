"""统一模型与磁盘输入，启动时创建固定的 JSON 快照。"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Protocol

from fly_ruler_core import artifacts
from fly_ruler_core.artifacts.manifest import _LAYOUT_VERSION, _SCHEMA_VERSION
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
        candidates: list[Path] = []
        for path in selected.rglob("manifest.json"):
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if (
                isinstance(raw, dict)
                and raw.get("schema_version") == _SCHEMA_VERSION
                and raw.get("layout_version") == _LAYOUT_VERSION
            ):
                candidates.append(path)
        if not candidates:
            raise FileNotFoundError(f"No supported FlyRuler artifact under {selected}")
        selected = max(
            candidates, key=lambda path: (path.stat().st_mtime_ns, str(path))
        )
    logging.getLogger(__name__).info("Graph artifact: %s", selected)
    return json.dumps(
        dict(artifacts.open(selected).topology()), ensure_ascii=False
    ).encode()

"""编译产物清单的共用版本与结构解析，不读取声明的文件内容。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import cast

from fly_ruler_core._filesystem import _filesystem_path

_SCHEMA_VERSION = 7
_LAYOUT_VERSION = 2


def _read_manifest(path: Path) -> dict[str, object]:
    """读取当前格式清单；拓扑读取和完整运行产物加载共用同一结构规则。"""
    raw: object = json.loads(_filesystem_path(path).read_text(encoding="utf-8"))
    if (
        not isinstance(raw, dict)
        or raw.get("schema_version") != _SCHEMA_VERSION
        or raw.get("layout_version") != _LAYOUT_VERSION
    ):
        raise ValueError(
            f"Unsupported FlyRuler artifact schema/layout; recompile this model: {path}"
        )
    if (
        not isinstance(raw.get("kind"), str)
        or raw.get("kind")
        not in {
            "system",
            "plan",
            "program",
            "native",
            "project",
            "bundle",
            "model-program",
            "target-program",
            "source-project",
        }
        or not isinstance(raw.get("key"), str)
        or not isinstance(raw.get("metadata"), dict)
        or not isinstance(raw.get("dependencies"), dict)
        or not isinstance(raw.get("files"), dict)
    ):
        raise ValueError(f"Malformed FlyRuler artifact manifest: {path}")
    return cast(dict[str, object], raw)

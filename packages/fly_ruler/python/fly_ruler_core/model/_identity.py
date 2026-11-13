"""模型程序身份覆盖计划之外已经确定的数学事实。"""

import hashlib
import json
from dataclasses import asdict

from .description import ModelDescription
from .resources import PreparedResources
from .settings import ModelSettings


def _program_key(
    plan_key: str,
    settings: ModelSettings,
    description: ModelDescription,
    resources: PreparedResources,
) -> str:
    """区分同一计划的数值设置及实际布局，不哈希不稳定的计划编码。"""
    return hashlib.sha256(
        json.dumps(
            {
                "model_program_version": 2,
                "plan_key": plan_key,
                "settings": asdict(settings),
                "layout": {
                    name: {
                        "size": space.total_size,
                        "variables": [asdict(info) for info in space.infos],
                    }
                    for name, space in description.spaces.items()
                },
                "execution_order": description.execution_order,
                "resources": resources.to_dict(),
            },
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()

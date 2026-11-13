"""生成侧共享的轻量资源映射契约，不装载 lowering。"""

from collections.abc import Mapping

type ResourceMap = Mapping[str, Mapping[str, object]]
"""完整资源路径到目标分析所消费的资源声明或准备结果。"""

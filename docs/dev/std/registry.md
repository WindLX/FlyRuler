# 注册与发现

`fly_ruler_std` 使用 `@register` 装饰器自动将 Block 注册到全局目录，支持外部工具发现和列举所有可用 Block。

## 注册 Block

```python
from .registry import register

@register(category="Continuous Systems")
class StateSpace(Block[...]):
    ...
```

`category` 决定 Block 在目录中的分组。当前分类：

- `Physics`
- `Wind`
- `Continuous Systems`
- `Actuators`
- `Connections`
- `Discrete Systems`

## 查询目录

```python
from fly_ruler_std.blocks.registry import catalog

all_blocks = catalog()
# → {
#     "Physics": [
#         {"cls": RigidBody6DOF, "metadata": {...}},
#         {"cls": ConstantGravity, "metadata": {...}},
#         {"cls": WGS84Gravity, "metadata": {...}},
#     ],
#     "Continuous Systems": [...],
#     ...
# }
```

每个条目包含：

| 字段       | 说明                                           |
| ---------- | ---------------------------------------------- |
| `cls`      | Block 类                                       |
| `metadata` | Block 元信息（名称、描述、Config JSON Schema） |

## JSON Schema 生成

`@register` 自动从 `Block.Config`（Pydantic）生成 JSON Schema，可用于：

- 外部 UI 自动生成 Block 配置表单
- API 文档的自动填充
- 工具链的 Block 发现（如 `fly_ruler_plot` 未来可能集成）

## 添加新分类

在 `registry.py` 中无需修改——`@register` 的 `category` 参数决定分组，新分类自动出现在 `catalog()` 结果中。

## 相关页面

- [Block 开发](/dev/std/block-dev)
- [标准库架构](/dev/std/)

# Block 开发

FlyRuler 的 Block 使用 `@fr.block` 装饰器定义：配置使用 Pydantic `BaseModel`，端口和动力学在函数体内声明。

## 基本结构

```python
import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field

class MyBlockConfig(BaseModel):
    dim: int = Field(1, gt=0)
    gain: float = Field(1.0)

_DEFAULT_CONFIG = MyBlockConfig()

@fr.block
def MyBlock(cfg: MyBlockConfig = _DEFAULT_CONFIG) -> None:
    u = fr.input("u", (cfg.dim,), description="Input signal")
    x = fr.state("x", (cfg.dim,), description="State")
    K = fr.param("K", default=np.eye(cfg.dim) * cfg.gain)

    y = K @ u
    dx = u - x / cfg.gain

    fr.output("y", y)
    fr.dynamics({x: dx})
    fr.effects(norm=fr.math.norm(x))
```

block 函数无返回值——所有声明直接写入当前 `PyIrBuilder`。

## 端口与语义

| 声明函数 | 说明 |
| --- | --- |
| `fr.input(name, dim, **meta)` | 输入端口 |
| `fr.state(name, dim, manifold="Euclidean", **meta)` | 连续状态 |
| `fr.dstate(name, dim, **meta)` | 离散状态 |
| `fr.param(name, default=..., **meta)` | 静态参数，维度从 `default` 推断 |

| 声明函数                         | 说明                         |
| -------------------------------- | ---------------------------- |
| `fr.output(name, value, **meta)` | 输出端口（可调用多次）       |
| `fr.dynamics({state: expr})`     | 连续动力学 dx/dt             |
| `fr.next_step({dstate: expr})`   | 离散状态更新                 |
| `fr.constrain({state: expr})`    | 积分后显式状态约束           |
| `fr.effects(name=expr)`          | 监控 probe                   |

## 参数默认值

`fr.param("gain", default=np.array([2.5]))` 为参数提供默认值。编译时 `model.p.default()` 返回完整默认向量；`model.p.build({"Root.block::gain": [3.0]})` 可按完整路径覆盖。

## 数学表达式

所有数学操作均可通过 `fr.math` 符号化调用： `fr.math.sin(x)`, `fr.math.cos(x)`, `fr.math.exp(x)`, `fr.math.log(x)`, `fr.math.sqrt(x)`, `fr.math.clip(x, lo, hi)`, `fr.math.where(cond, x, y)`, `fr.math.cross(a, b)`, `fr.math.norm(x)`, `fr.math.matmul(a, b)` 等。

详见 [Core API](/api/core-api#frmath)。

## 插值表

```python
table = fr.resource.interpolator(
    "my_table", grid_points=[x_bp, y_bp], values=z_data, method="linear")
# 在 block 中调用：val = table(x, y)
```

## 测试建议

每个 Block 编写编译级测试：

```python

@fr.system
def TestSys() -> None:
    u = fr.input("u", (1,))
    b = MyBlock(name="b")
    u >> b.u
    fr.export(y=b.y)

builder = TestSys(name="test")
model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(builder)
# verify model.continuous_fn / model.discrete_fn outputs
```

## 相关页面

- [Core Python API](/api/core-api)
- [标准库架构](/dev/std/)

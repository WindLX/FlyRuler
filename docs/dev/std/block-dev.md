# Block 开发

FlyRuler 的 Block 使用 `@fr.block` 装饰器定义：配置继承 `BaseConfig`，端口和动力学在函数体内声明。

## 基本结构

```python
import fly_ruler_core as fr
import numpy as np
from pydantic import Field

class MyBlockConfig(fr.BaseConfig):
    dim: int = Field(1, gt=0)
    gain: float = Field(1.0)

@fr.block
def MyBlock(cfg: MyBlockConfig = MyBlockConfig()):
    u = fr.input("u", (cfg.dim,), description="Input signal")
    x = fr.state("x", (cfg.dim,), description="State")
    K = fr.param("K", (cfg.dim, cfg.dim), default=np.eye(cfg.dim) * cfg.gain)

    y = K @ u
    dx = u - x / cfg.gain

    return fr.io(
        y=fr.output(y, dim=(cfg.dim,), description="Scaled output"),
        dynamics=fr.dynamics({x: dx}),
        effects=fr.effects(norm=fr.math.norm(x)),
    )
```

## 端口与语义

| 声明函数 | 说明 |
|---------|------|
| `fr.input(name, dim, **meta)` | 输入端口 |
| `fr.state(name, dim, manifold="Euclidean", **meta)` | 连续状态 |
| `fr.dstate(name, dim, **meta)` | 离散状态 |
| `fr.param(name, dim, *, default=..., **meta)` | 静态参数，`default=` 指定默认值 |

| fr.io 参数 | 说明 |
|-----------|------|
| `output_name=fr.output(expr, dim, **meta)` | 输出端口（可多个） |
| `dynamics=fr.dynamics({state: expr})` | 连续动力学 dx/dt |
| `next_step=fr.next_step({dstate: expr})` | 离散状态更新 |
| `constraints=fr.constrain({state: expr})` | 积分后约束（如四元数归一化） |
| `effects=fr.effects(name=expr, ...)` | 监控探针 |

## 参数默认值

`fr.param("gain", (1,), default=np.array([2.5]))` 为参数提供默认值。
编译时 `model.p.build({})` 自动填充默认值；`model.p.build({"gain": [3.0]})` 可覆盖。

## 数学表达式

所有 `MathBackend` 操作均可通过 `fr.math` 符号化调用：
`fr.math.sin(x)`, `fr.math.cos(x)`, `fr.math.exp(x)`, `fr.math.log(x)`,
`fr.math.sqrt(x)`, `fr.math.clip(x, lo, hi)`, `fr.math.where(cond, x, y)`,
`fr.math.cross(a, b)`, `fr.math.norm(x)`, `fr.math.matmul(a, b)` 等。

详见 [Core API](/api/core-api#frmath)。

## 插值表

```python
table = fr.resource.interpolator(
    "my_table", grid_points=[x_bp, y_bp], values=z_data, method="linear")
# 运行时：val = table(x, y)
```

## 测试建议

每个 Block 编写编译级测试：

```python
@fr.system
def TestSys():
    u = fr.input("u", (1,))
    b = MyBlock(key="b")
    fr.connect(u, b.u)
    return fr.outputs(y=b.y)

sys_ir = TestSys(backend=NumpyBackend)
model = Compiler(CompilerSpec(...)).compile(sys_ir)
# verify model.continuous_fn / model.discrete_fn outputs
```

## 相关页面

- [Core Python API](/api/core-api)
- [标准库架构](/dev/std/)

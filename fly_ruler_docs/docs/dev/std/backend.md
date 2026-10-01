# 后端抽象

FlyRuler 的公开 backend 对象位于 `fly_ruler_core.backends`。Block 与 libs 只表达 Signal/math 操作；CodeGen 在编译时把同一 IR lower 到对应 backend。

| Backend object | 适合场景 | 说明 |
| --- | --- | --- |
| `fr.backends.numpy` | 常规仿真、单元测试 | 默认 backend，返回 NumPy array |
| `fr.backends.casadi` | trim、linearize、native/project codegen | 符号表达式与 CasADi C code generation |
| `fr.backends.jax` | JIT、自动微分、批量计算 | 可选依赖，JAX x64 模型应显式设置环境 |

```python
import fly_ruler_core as fr

model = fr.Compiler(
    fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
).compile(builder)
```

backend 不是字符串，也不作为 `compile()` 的第二参数传入。缺少 JAX 或 CasADi 时，只有选择该 backend 的 import/compile 路径受影响；NumPy 模型不需要它们。

所有 std Block 应经由 `fr.math` 和 `MathBackend` 可表达的运算实现。CasADi 路径不能依赖 Python 真值判断，JAX 路径不能依赖数据相关 Python 分支或动态 shape。

相关页面：[标准库架构](/dev/std/)、[编译器](/dev/core/compiler)、[RL 环境](/guide/env)。

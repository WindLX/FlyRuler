# 后端抽象

FlyRuler 通过 `Backend` 泛型接口支持三种数学后端，实现同一套 Block 代码在不同计算后端上运行。

## 三种后端

Backend 类由 `fly_ruler_core` 统一提供：

```python
from fly_ruler_core import NumpyBackend, CasADiBackend, JAXBackend
```

| 后端            | 适合场景                       | 底层库        | 依赖类型 |
| --------------- | ------------------------------ | ------------- | -------- |
| `NumpyBackend`  | 常规数值仿真、单元测试         | NumPy + SciPy | 必需     |
| `CasADiBackend` | 配平优化、符号求导、自动微分   | CasADi SX/MX  | 必需     |
| `JAXBackend`    | 大批量仿真、GPU 加速、自动微分 | JAX + CUDA 12 | **可选** |

::: tip JAX 是可选依赖
`JAXBackend` 不会随 `fly-ruler-std` 默认安装。如需使用，请显式安装：

```bash
uv add "fly-ruler-std[jax]"
```

未安装 JAX 时，`JAXBackend` 为 `None`，`NumpyBackend` 与 `CasADiBackend` 不受影响。
:::

## 后端选择

```python
from fly_ruler_core import Compiler, CompilerSpec, NumpyBackend

# 后端通过 Compiler.compile(builder, backend) 传入
model = Compiler(
    CompilerSpec(integrator="rk4", dt=0.01, codegen_backend="numpy")
).compile(builder, NumpyBackend)
```

`backend` 参数负责 flat vector 的 pack/unpack 和 runtime 类型适配。
`codegen_backend` 指定 CodeGen 后端（`"numpy"` / `"casadi"` / `"jax"`），用于生成 block 表达式代码。

## 选择指南

| 场景                   | 推荐后端                           |
| ---------------------- | ---------------------------------- |
| 运行仿真、检查时序响应 | `NumpyBackend`                     |
| 寻找配平点、求解稳态   | `CasADiBackend`                    |
| 批量 Monte Carlo       | `JAXBackend`                       |
| 在工作点做线性化       | `CasADiBackend`（TrimSolver 执行） |

## 后端消费方式

Block 不直接导入具体后端模块。所有数学运算通过 `fr.math` 符号化调用，
CodeGen 后端在生成代码时 lower 到对应目标库。

## 添加新后端

1. 实现 `Backend` 协议
2. 实现对应的 `CodeGenBackend` 子类（继承 `StructuralCodeGen`）
3. 在 `CompilerSpec.codegen_backend` 中注册新后端名称

## 相关页面

- [标准库架构](/dev/std/)
- [Block 开发](/dev/std/block-dev)

# 标准库架构

`fly_ruler_std` 是建立在 `fly_ruler_core` 之上的 Python 标准建模库。

## 模块结构

```
fly_ruler_std/
├── blocks/          # 标准 Block（@fr.block 函数）
│   ├── physics/     # RigidBody6DOF, ConstantGravity, WGS84Gravity
│   ├── wind/        # SteadyWind, WindShear, DrydenTurbulence
│   ├── continous/   # StateSpace, TransferFunction, BoundedIntegrator, Derivative, ZeroPole
│   ├── actuator/    # SimpleActuator
│   ├── discrete/    # Delay, Memory
│   └── registry.py  # @register 装饰器 + catalog
├── libs/            # 工程函数库
│   ├── atmosphere.py
│   ├── coordinates.py
│   ├── rotation.py
│   ├── units.py
│   └── linear_system/
├── runtime/         # 运行时工具
│   ├── record/      # Recorder + Loader
│   ├── trim/        # TrimSolver + TrimSpec
│   ├── linearize/   # LinearizationSolver
│   └── debugger/    # Debugger (WIP)
└── codegen/         # CasADi → C++ 原生代码生成
```

注意：`backends/` 和 `integrator/` 已迁移到 `fly_ruler_core`。标准 Block 不再基于类继承，而是使用 `@fr.block` signal-first 函数。

## 设计原则

### 后端无关

所有 Block 代码不直接 `import numpy`、`import casadi` 或 `import jax`。所有数学运算通过 `fr.math` 符号化接口进行：

```python
@fr.block
def MyBlock(cfg):
    u = fr.input("u", (3,))
    # 所有数学运算通过 fr.math 表达
    y = fr.math.sin(u) + fr.math.cos(u)
    fr.output("y", y)
```

CodeGen 后端将表达式 lower 到具体目标库。这使得同一个 Block 可以在三种后端上运行而无须修改。

### Config 驱动

每个 Block 有 `Config` 类（Pydantic `BaseModel`），定义可配置参数：

```python
from pydantic import BaseModel, Field

class StateSpaceConfig(BaseModel):
    xdim: int = Field(1, gt=0)
    udim: int = Field(1, gt=0)
    ydim: int = Field(1, gt=0)
```

Config 自动生成 JSON Schema，用于 Block 发现（`catalog`）。

### 自定义 Block

见 [Block 开发](/dev/std/block-dev)。

## 积分器

积分器已迁移到 `fly_ruler_core`，以 `ButcherTableau` + CodeGen 内联方式工作。
编译时通过 `CompilerSpec(integrator="rk4")` 字符串选择，不再有运行时分派的积分器类。

详见 [积分器与流形](/dev/std/integrator)。

## 相关页面

- [后端抽象](/dev/std/backend)
- [Block 开发](/dev/std/block-dev)
- [积分器与流形](/dev/std/integrator)
- [注册与发现](/dev/std/registry)

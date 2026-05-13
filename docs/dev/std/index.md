# 标准库架构

`fly_ruler_std` 是建立在 `fly_ruler_core` 之上的 Python 标准建模库。

## 模块结构

```
fly_ruler_std/
├── blocks/          # 18 个标准 Block
│   ├── physics/     # RigidBody6DOF, ConstantGravity, WGS84Gravity
│   ├── wind/        # SteadyWind, WindShear, DrydenTurbulence
│   ├── continous/   # StateSpace, TransferFunction, Integrator, Derivative, ZeroPole
│   ├── actuator/    # SimpleActuator
│   ├── connection/  # Mux, Demux, Selector
│   ├── discrete/    # Delay, Memory
│   ├── registry.py  # @register 装饰器 + catalog
│   └── std.py       # Block 基类包装
├── libs/            # 工程函数库
│   ├── atmosphere.py
│   ├── coordinates.py
│   ├── rotation.py
│   ├── units.py
│   └── linear_system/
├── backends/        # 数学后端
│   ├── numpy_backend.py
│   ├── casadi_backend.py
│   └── jax_backend.py
├── runtime/         # 运行时工具
│   ├── record/      # Recorder
│   ├── trim/        # TrimSolver + TrimSpec
│   ├── linearize/   # LinearizationSolver
│   └── debugger/    # Debugger (WIP)
└── integrator/      # 积分器
```

## 设计原则

### 后端无关

所有 Block 代码不直接 `import numpy`、`import casadi` 或 `import jax`。所有数学运算通过抽象 `MathBackend` 接口进行：

```python
class Block:
    def __init__(self, backend: Type[MathBackend[Symbol]], ...):
        self.backend = backend  # 泛型依赖注入

    def compute_input_dep_outputs(self, t, x, xd, u, p):
        backend = self.backend
        # backend.add(...), backend.matmul(...), backend.sin(...)
```

这使得同一个 Block 可以在三种后端上运行而无须修改。

### Config 驱动

每个 Block 有 `Config` 类（Pydantic），定义可配置参数：

```python
class _StateSpaceConfig(BlockConfig):
    xdim: int = Field(1, gt=0)
    udim: int = Field(1, gt=0)
    ydim: int = Field(1, gt=0)
```

Config 自动生成 JSON Schema，用于 Block 发现（`catalog`）。

### 自定义 Block

见 [Block 开发](/dev/std/block-dev)。

## 相关页面

- [后端抽象](/dev/std/backend)
- [Block 开发](/dev/std/block-dev)
- [积分器与流形](/dev/std/integrator)
- [注册与发现](/dev/std/registry)

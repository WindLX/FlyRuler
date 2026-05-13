# 系统搭建

用 FlyRuler 建模的第一步是用 Python API 把 Block 组合成 System，然后通过编译器生成可执行模型。

## System 与 Backend

```python
from fly_ruler_core import System
from fly_ruler_std.backends import NumpyBackend

system = System(NumpyBackend, name="my_system")
```

`System` 的第一个参数是数学后端。可选项：

| $\mathrm{Backend}$ | 适合场景             |
| ------------------ | -------------------- |
| `NumpyBackend`     | 常规数值仿真         |
| `CasADiBackend`    | 配平优化、符号求导   |
| `JAXBackend`       | 大批量仿真、自动微分 |

## 添加 Block

```python
from fly_ruler_std.blocks.continous import StateSpace

ss = system.add_block(
    StateSpace,
    name="my_ss",
    config=StateSpace.Config(xdim=2, udim=1, ydim=1),
)
```

`add_block` 签名：`add_block(BlockClass, name, config)`

- `BlockClass`: Block 类型（不是实例）
- `name`: 系统内唯一名称
- `config`: Block 的 Config 对象（Pydantic）

## 连接端口

```python
# Block A 的输出 → Block B 的输入
system.connect(block_a.output_port, block_b.input_port)
```

连接遵循两条规则：
1. 一个输入端口只能连到一个输出端口（多对一）
2. 连接的两端维度必须兼容

## 暴露系统端口

```python
system.expose_input("sys_input", block.in_port)
system.expose_output("sys_output", block.out_port)
```

`expose_input / expose_output` 把内部端口提升为系统级接口。外部通过 `system.sys_input.path` 和 `system.sys_output.path` 访问。

## 常用组合范式

### 范式 1：开环控制

```python
# 信号发生器 → StateSpace → 记录
ss = system.add_block(StateSpace, name="plant", config=StateSpace.Config(xdim=2, udim=1, ydim=1))
system.expose_input("u", ss.u)
system.expose_output("y", ss.y)
```

### 范式 2：闭环控制

```python
# 控制器 + 被控对象串联
ctrl = system.add_block(StateSpace, name="controller", config=...)
plant = system.add_block(StateSpace, name="plant", config=...)

system.expose_input("ref", ctrl.u)
system.connect(ctrl.y, plant.u)      # 控制器输出 → 对象输入
system.connect(plant.y, ctrl.u)      # 对象输出 → 控制器输入（反馈）
system.expose_output("y", plant.y)
```

### 范式 3：六自由度 + 重力 + 风

```python
rb = system.add_block(RigidBody6DOF, name="airframe", config=...)
grav = system.add_block(WGS84Gravity, name="gravity", config=...)
wind = system.add_block(SteadyWind, name="wind", config=SteadyWind.Config(enable_wind_shear=True))

system.connect(rb.quat, wind.quat)
# ... 进一步连接力、力矩等
```

## 编译

```python
from fly_ruler_core import Compiler, CompilerSpec
from fly_ruler_std.integrator import RK4Integrator

model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(system)
```

编译后的 `CompiledModel` 提供：
- `model.discrete_fn(t, x, xd, u, p)` — 离散时间步进函数
- `model.build_x(...)` / `model.build_u(...)` / `model.build_p(...)` — 向量构造器
- `model.get_x(...)` / `model.get_y(...)` — 从扁平向量反解为端口映射

### 参数默认值

`model.build_p({})` 允许传入空字典。标准 Block 已声明安全默认值，缺失参数会自动填充：

```python
# 快速原型：使用默认参数
p0 = model.build_p({})

# 覆盖部分参数
p = model.build_p({
    body.mass.path: 10000.0,
    body.inertia.path: np.diag([5000, 20000, 20000]),
})
```

无默认值的参数自动补 `0`。建议在真实模型中显式覆盖物理参数。

## 下一步

- 全部 Block 列表：[Block 总览](/guide/blocks/)
- 编译内部机制：[编译器](/dev/core/compiler)
- 积分器选择与流形约束：[积分器](/dev/std/integrator)

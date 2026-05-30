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

Block 创建后会把端口绑定为真实 Python 属性，因此可以写 `ss.u`、`ss.y`、
`body.quat`。如果端口名是 Python 关键字或与已有属性冲突，也可以使用字典访问：

```python
mem_in = mem.inputs["in"]
gain = actuator.params["gain"]
```

## 连接端口

```python
# Block A 的输出 → Block B 的输入
system.wire(block_a.output_port >> block_b.input_port)
```

`wire()` 可一次接收多条连接：

```python
system.wire(
    sensor.y >> controller.u,
    controller.y >> plant.u,
)
```

兼容模式下也可以使用 `system.connect(src, dst)` 逐条连接；推荐新模型使用
`wire(src >> dst)`，因为它更接近系统框图。

连接遵循两条规则：
1. 一个输入端口只能连到一个输出端口（多对一）
2. 连接的两端维度必须兼容

## 暴露系统端口

```python
system.expose_input("sys_input", block.in_port)
system.expose_output("sys_output", block.out_port)
```

`expose_input / expose_output` 把内部端口提升为系统级接口。编译后，暴露端口会进入
`model.u` 或 `model.y` 顶层变量空间。

```python
model.u.names()  # ["sys_input"]
model.y.names()  # ["sys_output"]
```

如果希望顶层状态或参数使用更稳定的语义名，可以给接口加 alias：

```python
system.interface.alias("mass", body.mass)
system.interface.alias("rpm", rotor.motor_rpms_out)

# 一个语义名也可以同时写入多个底层参数，例如刚体质量和重力力模块质量
system.interface.alias("mass", body.mass, gravity_force.mass)
```

Alias 只影响 `model.u/y/x/xd/p` 中的用户可见名字，不改变底层拓扑 path。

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
system.wire(
    ctrl.y >> plant.u,      # 控制器输出 → 对象输入
    plant.y >> ctrl.u,      # 对象输出 → 控制器输入（反馈）
)
system.expose_output("y", plant.y)
```

### 范式 3：六自由度 + 重力 + 风

```python
rb = system.add_block(RigidBody6DOF, name="airframe", config=...)
grav = system.add_block(WGS84Gravity, name="gravity", config=...)
wind = system.add_block(SteadyWind, name="wind", config=SteadyWind.Config(enable_wind_shear=True))

system.wire(rb.quat >> wind.quat)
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
- `model.u` / `model.x` / `model.xd` / `model.p` — 顶层变量空间，用语义名构造扁平向量
- `model.y` — 顶层输出空间，用语义名读取输出向量

```python
model.u.names()
model.y.names()

u = model.u.build({"sys_input": 0.5})
outputs = model.y.read(y_flat)
```

### 参数默认值

`model.p.build({})` 允许传入空字典。标准 Block 已声明安全默认值，缺失参数会自动填充：

```python
# 快速原型：使用默认参数
p0 = model.p.build({})

# 覆盖部分参数
p = model.p.build({
    "mass": 10000.0,
    "inertia": np.diag([5000, 20000, 20000]),
})
```

无默认值的参数自动补 `0`。建议在真实模型中显式覆盖物理参数。

底层兼容 API `model.build_x/build_u/build_p/get_x/get_y` 仍然可用，适合调试编译器布局或需要完整拓扑 path 的高级场景。

### 变量空间细节

每个变量空间都支持：

```python
model.u.names()       # 变量名列表
model.p.table()       # name/kind/dim/unit/description/paths
model.x["quat"]       # VariableRef，含 name/path/dim/unit/port
model.p.refs("mass")  # alias 映射到多个底层端口时查看全部引用
```

构造向量时可以使用顶层名、完整 path 或 `VariableRef`：

```python
u = model.u.build({"sys_input": 0.5})
p = model.p.build({model.p["inertia"]: inertia})
```

推荐应用代码使用顶层名；完整 path 主要用于编译器调试、序列化和高级工具。序列化后的系统 JSON 可以通过 [Graph 工具](/guide/graph) 可视化浏览拓扑结构。

## 下一步

- 全部 Block 列表：[Block 总览](/guide/blocks/)
- 查看拓扑结构：[Graph 工具](/guide/graph)
- 编译内部机制：[编译器](/dev/core/compiler)
- 积分器选择与流形状态：[积分器](/dev/std/integrator)

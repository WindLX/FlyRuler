# 系统搭建

FlyRuler 的唯一建模入口是 `@fr.block` + `@fr.system`：用纯 Python 函数描述组件行为，用表达式构建连接。

## 定义 Block

```python
import fly_ruler_core as fr
from pydantic import BaseModel


class GainConfig(BaseModel):
    gain: float = 2.0


_DEFAULT_GAIN = GainConfig()


@fr.block
def Gain(cfg: GainConfig = _DEFAULT_GAIN) -> None:
    u = fr.input("u", (1,))
    k = fr.param("gain", default=[cfg.gain])
    y = k * u
    fr.output("y", y)
```

配置类使用 Pydantic `BaseModel`，block 通过 `Block(name="...")` 实例化。Block 函数无返回值，所有声明直接写入当前 `PyIrBuilder`。

## 搭建 System

```python
import fly_ruler_core as fr


@fr.system
def MySystem() -> None:
    u = fr.input("u", (1,))
    g = Gain(GainConfig(gain=3.0), name="gain")
    u >> g.u
    fr.export(y=g.y)


builder = MySystem(name="my_system")
```

系统函数返回 `PyIrBuilder`，不接收 `backend=` 参数。后端只由 `CompilerSpec.backend` 决定，`Compiler.compile()` 只接收 builder。

| Backend              | 适合场景                                 |
| -------------------- | ---------------------------------------- |
| `fr.backends.numpy`  | 常规数值仿真                             |
| `fr.backends.casadi` | 配平优化、符号求导与 native codegen 输入 |
| `fr.backends.jax`    | JAX 自动微分与批量计算                   |

## 连续状态与动力学

```python
@fr.block
def Integrator(cfg):
    x = fr.state("x", (1,))
    u = fr.input("u", (1,))
    fr.output("y", x)
    fr.dynamics({x: u})
```

状态通过 `fr.state(name, dim)` 声明。动力学由 `fr.dynamics({state: expr})` 指定，右侧可以是任意表达式。

## 离散状态

```python
@fr.block
def Delay(cfg):
    z = fr.dstate("z", (1,))
    u = fr.input("u", (1,))
    fr.output("y", z)
    fr.next_step({z: u})
```

## 参数

```python
k = fr.param("gain", default=[2.5])
```

参数维度应显式给出或由 `default` 推断。使用 `model.p.default()` 构建完整默认参数向量，或用 `model.p.build({"Root.block::param": value})` 按完整路径覆盖部分参数。

## 约束

```python
fr.constrain({position: fr.math.clip(position, lower, upper)})
```

SO3 quaternion/matrix state 由 core 的 `rkmk` 或 `projected` 策略保持约束，不要在 Block 中把 3 维 tangent derivative 改写为 4 维 quaternion derivative。

## 效果 (Effects)

```python
fr.effects(energy=0.5 * mass * v**2)
```

`fr.effects()` 可以在 Block、System 和嵌套 subsystem 中声明。Block effect 的完整路径是 `<block>::<name>`；System effect 的完整路径是 `<system>::<name>`。System 本身不是执行实体，因此 core 会在当前作用域自动建立一个 synthetic `Effect` Block，显式连接表达式依赖，并只在 observation/finalize 阶段计算；用户读取和 Recorder 看到的仍是 System 公共路径，不会泄漏 synthetic owner 名称。

```python
@fr.system
def Aircraft() -> None:
    aero = Aerodynamics(name="aero")
    body = RigidBody(name="body")
    fr.effects(
        load_power=fr.math.dot(aero.force, body.velocity),
        total_force=fr.math.norm(aero.force),
    )
```

effect 不影响状态和拓扑反馈，但它的 producer 依赖仍参与正常 routing 与调度。Block effect 在完整 `continuous_fn` 中计算；System synthetic effect 不进入 RK dynamics slice，`discrete_fn` 在积分和约束完成后只计算一次最终值。使用 `model.effects.read(effects_flat, by="path")` 按完整路径读取。

## 数学表达式

`fr.math` 提供向量化操作：

```python
fr.math.sin(x), fr.math.cos(x), fr.math.exp(x)
fr.math.concatenate([a, b], axis=0)
fr.math.stack([a, b], axis=0)
fr.math.reshape(x, (3, 3))
fr.math.clip(x, lower, upper)
fr.math.where(cond, x, y)
fr.math.cross(a, b)
fr.math.norm(v)
fr.math.smooth_norm(v, epsilon=1.0e-3)
fr.math.smooth_abs(x, epsilon=1.0e-3)
fr.math.smooth_clip(x, lower, upper, epsilon=1.0e-3)
```

精确 `abs/norm/sqrt/clip` 与 regularized 运算服务于不同语义；不要用无量纲小常数拼接物理公式。选择原则见[可微建模与奇异点](/guide/differentiable-modeling)。

## 调度粒度与代数环

FlyRuler 当前采用 **Block 级 Phase 2 调度**。编译器会逐个分析每个输出表达式，把输出分为：

- **state-dependent output**：只依赖状态、参数和常量，进入 Phase 1。
- **input-dependent output**：依赖当前输入，进入 Phase 2，并按 Block 拓扑顺序执行。

需要注意的是，Phase 2 的执行单位仍然是 Block，而不是单个 output 表达式。也就是说，如果同一个 Block 中既有“只依赖部分输入的早期派生量”，又有“依赖反馈信号的主计算量”，编译器不会在这个 Block 内继续拆分执行顺序。

例如下面这种结构在数学上可能没有真实代数环：

```text
A.altitude = f(A.position)
B.wind     = g(A.altitude)
A.force    = h(B.wind, A.velocity)
```

但如果 `altitude` 和 `force` 都来自同一个 `A` Block，当前调度器会保守地把它看成：

```text
A -> B -> A
```

从而报告代数环。解决方式是把反馈边界上的早期派生量放到独立位置：

```python
altitude = fr.math.vector([-eom.pos_ned_out[2]])
altitude >> wind.altitude
```

而不是：

```python
aero.altitude >> wind.altitude
```

建模时可以按以下规则处理：

- 如果一个量要驱动下游 Block，而下游输出又会回到当前 Block，请优先在 system 层直接构造该量，或拆成独立小 Block。
- 不要把“状态/运动学前处理”和“受反馈影响的力、矩、传感器、控制律主计算”混在同一个大 Block 里。
- 对真实代数反馈，例如 `wind -> airspeed -> dryden -> wind`，需要用上一拍量、离散延迟、状态滤波或更合适的物理输入显式破环；FlyRuler 当前不做隐式代数方程求解。

未来 core 可以演进到 port/expression 级调度，但这会改变执行计划和 CodeGen 结构；当前版本以 Block 级语义为准。

## 查询 Plant 局部 Jacobian

Controller 需要 Plant 当前局部导数时，在组合 System 层声明查询，而不修改 Plant Block：

```python
effectiveness = fr.jacobian(
    output=plant.angular_acceleration,
    wrt=plant.actuator_position,
    name="control_effectiveness",
)
effectiveness >> controller.effectiveness
```

查询只能接受当前 System 可见的 Float 物理 Signal。SO3 自动使用 3 维右平凡化 tangent coordinates；NumPy 不支持自动微分，JAX/CasADi 与 CasADi 派生的 native/C++/PX4 target 支持。`wrt` 当前值是显式调度依赖，因此 Jacobian 反馈不会绕过代数环检查。完整数学语义与合法打环方式见 [System 级自动流形 Jacobian](/guide/system-jacobian)。

## 编译

```python
model = fr.Compiler(
    fr.CompilerSpec(
        backend=fr.backends.numpy,
        integrator="rk4",
        dt=0.01,
        verbosity="summary",
    )
).compile(builder)
```

编译后的 `CompiledModel` 提供：

- `model.continuous_fn(t, x, xd, u, p)`
- `model.discrete_fn(t, x, xd, u, p)`
- `model.constrain_fn(t, x, xd, u, p)`
- `model.x / u / xd / p / y` 变量空间

```python
u0 = model.u.build({"my_system::u": np.array([0.5])})
p0 = model.p.default()
p1 = model.p.build({"my_system.gain::gain": np.array([3.0])})
outputs = model.y.read(y_flat, by="path")
```

模型仓库通常将顶层命名为 `Root`，对应路径为 `Root::u` 和 `Root.gain::gain`。路径分隔规则是 system/block 层级使用 `.`，端口使用 `::`。

## 下一步

- 全部 Block 列表：[Block 总览](/guide/blocks/)
- 飞行器拆分与验证：[飞机模型实践](/guide/aircraft-modeling)
- 查看拓扑结构：[Graph 工具](/guide/graph)
- 编译内部机制：[编译器](/dev/core/compiler)

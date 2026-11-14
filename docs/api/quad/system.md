# fr_quad.system

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler 六自由度四旋翼的顶层接线。

世界量使用 NED 轴，机体系量使用 FRD 轴；四元数状态为 scalar-first `[w, x, y, z]`，表示 body 相对 NED 的姿态。刚体方程与 SO(3) 积分委托给标准 `RigidBody6DOFQuaternion` 块，本模块只负责装配各物理子系统。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`QuadSystem`](#quadsystem)                   | 函数 | 本页     |
| [`build_initial_state`](#build_initial_state) | 函数 | 本页     |

## 定义

<a id="quadsystem"></a>

### `QuadSystem`

```python
def QuadSystem(cfg: QuadRotorConfig = _DEFAULT_CONFIG) -> None
```

装配完整被控对象并导出真值与测量信号。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>QuadRotorConfig</code> | <code>_DEFAULT_CONFIG</code> | 四旋翼配置，提供质量、惯量、动力标定、地面接触与传感器噪声参数。 |

> [!NOTE]
>
> 信号流为：电机指令 -> 电机滞后 -> RPM -> 螺旋桨力与力矩；NED 风 -> FRD 相对气流速度 -> 机体阻力；重力与四点地面接触载荷；以上汇总后进入刚体，刚体真值、比力与 RPM 再组成传感器向量。
>
> 根输入端口：
>
> - `motor_cmds`：`(4,)` 归一化电机指令，固定旋翼顺序 `FR, RL, FL, RR`。
> - `wind_ned`：`(3,)` 外部给定 NED 风速，m/s。
> - `sensor_noise`：`(19,)` 固定 19 通道布局的标准化噪声。
>
> 传感器噪声是显式输入，因此确定性、随机与 HITL 调用方共享同一个被控对象。

实现位置：`models/fr_quad/src/fr_quad/system.py:34`

<a id="build_initial_state"></a>

### `build_initial_state`

```python
def build_initial_state(model: RuntimeInstance, cfg: QuadRotorConfig = _DEFAULT_CONFIG, *, altitude_agl_m: float = 0.0, motor_rpm: float | None = None) -> np.ndarray
```

在指定离地高度构造水平静止的初始状态。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance</code> | <code>—</code> | 编译后的 <code>QuadSystem</code>，其完整变量路径用于组装状态。 |
| <code>cfg</code> | <code>QuadRotorConfig</code> | <code>_DEFAULT_CONFIG</code> | 编译 <code>model</code> 时使用的配置。 |
| <code>altitude_agl_m</code> | <code>float</code> | <code>0.0</code> | 最低配置接触点到地面的间隙，m，必须非负；取 0 时接触点 位于静态弹簧预压位置，而不是重心高度为零。 |
| <code>motor_rpm</code> | <code>float \| None</code> | <code>None</code> | 可选的四旋翼统一初始转速，rpm；<code>None</code> 使用配置的标称近似 悬停转速，取 0 适合落震试验。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>np.ndarray</code> | <code>np.ndarray</code> 初始状态向量，四元数为 scalar-first 单位四元数。 |

**异常**

| 类型                    | 说明                                     |
| ----------------------- | ---------------------------------------- |
| <code>ValueError</code> | <code>altitude_agl_m</code> 为负时抛出。 |

> [!NOTE]
>
> 在启用接触且间隙为零时，重心会因静态弹簧压缩 `mg/(N*k)` 下移，使四个接触点只在 `motor_rpm=0` 时平衡标称重力。非零初始转速会额外产生升力，因此不是地面平衡态。

```python
from fly_ruler_core import ModelSettings, artifacts, compiler, targets

from fr_quad import QuadSystem, build_initial_state, load_config

cfg = load_config("models/fr_quad/config.toml")
ir = QuadSystem.build("Root", cfg)
settings = ModelSettings(integrator="rk4", dt=0.01)
program = compiler.prepare(ir, settings=settings)
model = runtime.bind(compiler.compile(program, target=targets.casadi))
x0 = build_initial_state(model, cfg, altitude_agl_m=1.0)
```

实现位置：`models/fr_quad/src/fr_quad/system.py:159`

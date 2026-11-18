# 组装与配置

用 `QuadRotorConfig()` 就能构建标称四旋翼；需要修改标定或机体参数时，再传入局部配置或 TOML。刚体、重力和接触算法来自 std，模型包只拥有这架四旋翼的参数、载荷与接线。

## 最小可运行

```python
import fly_ruler_core as fr
from fr_quad import QuadRotorConfig, QuadSystem

cfg = QuadRotorConfig()
program = fr.compiler.prepare(
    QuadSystem.build("quad", cfg),
    settings=fr.ModelSettings(integrator="rk4", dt=0.01),
)
model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
```

`build` 返回模型声明，`prepare` 固定数值设置，`compile` 生成目标程序，`bind` 创建运行实例。顶层显示名称 `quad` 不决定变量路径；独立模型的规范根是 `Root`，嵌套路径通过 `QuadPaths` 显式给出。

## 八个块怎么接

| 实例 | 来源 | 负责 |
| --- | --- | --- |
| `mass` | `MassProperties` | 质量和对称惯量扰动，输出质量、惯量及逆惯量 |
| `rb` | std `RigidBody6DOFQuaternion` | 外部质量模式的六自由度刚体与 SO3 积分 |
| `rotor` | `QuadRotorMotor` | 指令 → PWM → 目标 RPM → 一阶转速动态 |
| `aero` | `QuadRotorAerodynamics` | 推力表、X 型力矩、反扭矩和机体阻力 |
| `gravity` | std `ConstantGravity` | NED 重力，质量接同一运行时质量源 |
| `wind` | `ExternalWind` | NED 风旋转到 FRD |
| `ground` | std `GroundContact` | 四点滑橇接触；关闭时接触载荷为零，仍保留诊断 |
| `sensor` | `QuadSensor` | 19 通道物理观测及外部噪声缩放 |

系统汇总气动、接触和旋转后的重力，再送入刚体；比力排除重力、包含接触力。反馈从 `y/clean_y` 读取，原始状态从 `x` 读取，质量、载荷和接触诊断从 effects 读取。

## 配置从哪来

整机配置只聚合组件配置。修改电机时间常数不需要接触质量、传感器或接线：

```python
from fr_quad import MotorConfig, QuadRotorConfig

cfg = QuadRotorConfig(motor=MotorConfig(motor_time_constant=0.04))
```

TOML 使用同一棵配置树，省略字段使用标称值；完整标定见 `models/fr_quad/config.toml`：

```toml
[mass]
mass = 1.612868879
inertia = [
  [0.00937366, -0.00011772, 0.00007083],
  [-0.00011772, 0.01175506, -0.00011032],
  [0.00007083, -0.00011032, 0.01753355],
]
relative_limit = 0.5

[motor]
motor_time_constant = 0.02

[aero]
arm_length = 0.205
relative_limit = 0.5
```

用 `load_config(path)` 加载。局部配置拒绝未知字段与非有限数值；标定轴必须递增，惯量必须对称正定。逆惯量由质量组件从惯量计算，不作为第二份配置输入。质量、电机、载荷和传感器结构值不可变；std 的地面配置沿用其既有可变契约。初始转速和初始姿态在初始化时指定，不属于编译配置。

## 编译期定什么

标定、安装几何、局部扰动上界属于配置；积分器和步长属于 `ModelSettings`；执行后端属于目标生成。运行时不确定度在 `model.p` 中修改，无需重编译。

JAX 高精度对照需要显式开启 x64，普通仿真不自动改变 JAX 策略：

```python
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime

configure_jax_runtime(
    JaxRuntimePolicy(platforms=("cpu",), preallocate=False, enable_x64=True)
)
```

## 边界与坑

| 现象 | 处理 |
| --- | --- |
| 修改配置后结果没变 | 把新配置传入 `QuadSystem.build` 并重新准备、生成 |
| 想做自由落体却有升力 | 初始化传 `motor_rpm=0.0`，输入传四路 `-1.0` |
| 想改变旋翼数量或布局 | 本模型固定四旋翼 X 型；改变布局需要同步力矩公式与数值回归 |
| 想在当前目录外运行 | 用标称 Python 配置，或给 `load_config` 一个明确文件路径 |

## 这一章用到的 API

- [quad 公开接口](/api/quad/index)：配置、系统与模型使用工具
- [整机配置](/api/quad/config)：`QuadRotorConfig`、`load_config`
- [电机与载荷](/api/quad/components/rotor)：`MotorConfig`、`RotorLoadsConfig`
- [core 编译器](/api/core/compiler/index)：准备与目标生成

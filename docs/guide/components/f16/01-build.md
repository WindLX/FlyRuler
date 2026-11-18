# 组装与编译

F-16 模型由一份 `F16Config` 和一次 `F16System.build` 装配出来，再交给编译器生成可执行后端。这一章给出最小可运行流程、配置分组与编译期选项。

## 最小可运行

```python
import fly_ruler_core as fr
from fr_f16 import F16Config, F16System

cfg = F16Config.default()
builder = F16System.build("Root", cfg)
program = fr.compiler.prepare(builder, settings=fr.ModelSettings(integrator="rk4", dt=0.01))
target_program = fr.compiler.compile(program)
model = fr.runtime.bind(target_program)
```

`F16System` 是 `@fr.system` 装配定义，`build("DisplayName", cfg)` 创建模型声明；显示名不决定规范路径，独立系统根为 `Root`。完整脚本见 `models/fr_f16/examples/simulate.py`。

## 配置分组

`F16Config` 只聚合局部物理配置，默认常数由 NASA/pyf16 换算到 SI：

| 字段 | 局部配置 | 负责 |
| --- | --- | --- |
| `mass` | `F16MassConfig` | 质量、3×3 FRD 惯量与相对扰动上界 |
| `aero` | `F16AeroConfig` | HIFI 参考几何、重心、迎角/侧滑限幅、大气与系数扰动 |
| `actuator` | `F16ControlLimits` | 推力/三舵面的位置、速率与增益 |
| `lef` | `F16LEFConfig` | LEF 调度的大气口径 |
| `wind` | `F16WindConfig` | 风切变、稳态风、Dryden 参数与翼展 |
| `propulsion` | `F16PropulsionConfig` | 实际轴向推力扰动上界 |
| `sensor_noise` | `F16SensorNoiseConfig` | 固定 23 通道标准差 |
| `ground` | std `GroundContactConfig` | 三轮接触布局，默认关闭 |

选择 `F16Config.default(atmosphere="atmos76", enable_ground=True)`，工厂把同一大气口径传给气动与 LEF，把气动翼展传给 Dryden，并按质量构造起落架静载荷。需要改变几何或质量时，显式传入局部配置：

```python
from fr_f16 import F16AeroConfig, F16MassConfig

cfg = F16Config.default(
    aero=F16AeroConfig(b=10.0),
    mass=F16MassConfig(mass=9500.0),
)
```

局部配置冻结并拒绝未知字段、非有限值与非法区间；惯量必须对称正定，逆惯量由质量块从运行时张量推导，不作为第二份配置输入。std 地面配置保留自身可变契约。后续替换局部配置不隐式重建其他模块，共享几何重新组合时用工厂。

初值由独立的 `F16InitialCondition` 提供，不属于 `F16Config`；改变初值无需重新编译。气动数据随包分发，声明气动块时校验并固定为模型资源，不在仿真步内读取。

## 编译期选项

| 选项 | 取值 | 影响 |
| --- | --- | --- |
| `integrator` | `"rk4"`、`"euler"` 等 | 连续状态的积分方法，步长由 `dt` 决定 |
| `dt` | 秒 | 每次推进的时间步长，噪声与记录频率都按它对齐 |
| `target` | 默认 CasADi；也可显式选 `numpy`、`casadi`、`jax` | 生成的后端源码；配平与线性化需要 CasADi |
| `OperationContext.store` | 路径 | 显式持久缓存位置；缺省使用操作持有的临时目录 |

F-16 的后端比较示例在需要匹配高精度参考时会配置 x64。JAX 默认使用 float32，FlyRuler 不会自动开启 x64；只有需要 float64 时，才在首次导入 JAX 前显式配置运行策略：

```python
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime

configure_jax_runtime(
    JaxRuntimePolicy(platforms=("cpu",), preallocate=False, enable_x64=True)
)
```

想要 C++/pybind11 扩展时，从同一模型程序选择 native 目标，并绑定运行实例：

```python
import fly_ruler_core as fr

program = fr.compiler.prepare(builder, settings=fr.ModelSettings(integrator="rk4", dt=0.01))
native = fr.runtime.bind(
    fr.compiler.compile(program, target=fr.targets.NativeTarget())
)
```

## 边界与常见坑

| 情况 | 说明 |
| --- | --- |
| 切换 `atmosphere` | `pyf16` 与 `atmos76` 两套参考各自独立，改默认大气要同步覆盖两者的期望值 |
| 打开地面接触 | 必须用 `F16Config.default(enable_ground=True)`，否则系统里不会挂地面块 |
| 缩放与构型 | F-16 模型没有缩比开关，尺度由质量与气动配置共同决定 |
| JAX 与高精度参考有差异 | JAX 默认使用 float32；参考若要求 float64，则在首次导入 JAX 前于 `JaxRuntimePolicy` 中显式启用 x64 |
| 配平示例 | `just example-trim` 内部用 CasADi，NumPy 或 JAX 编译的模型不能配平 |

## 这一章用到的 API

- [`fr.compiler.prepare`、`fr.compiler.compile`、`ModelSettings`](/api/core/compiler/index)：编译入口与步长、积分器设置
- [`targets`](/api/core/targets)：三个后端目标与 `NativeTarget`
- [`configure_jax_runtime`、`JaxRuntimePolicy`](/api/core/runtime/jax_config)：JAX 平台与 x64
- [`F16Config`](/api/f16/config)：配置分组与默认值
- [`F16System`](/api/f16/system)：装配入口与变量路径前缀

## 相关页面

- [初值、输入与参数](/guide/components/f16/02-state-input)：下一步给模型喂数据
- [f16 实现](/dev/components/f16/01-architecture)：装配与语义边界
- [f16 组件](/guide/components/f16)：回到概览

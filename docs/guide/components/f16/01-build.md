# 组装与编译

F-16 模型由一份 `F16Config` 和一次 `F16System.build` 装配出来，再交给编译器生成可执行后端。这一章给出最小可运行流程、配置分组与编译期选项。

## 最小可运行

```python
from fly_ruler_core import runtime

from fly_ruler_core import ModelSettings, artifacts, compiler
from fr_f16 import F16Config, F16System

cfg = F16Config.default()
builder = F16System.build("Root", cfg)
program = compiler.prepare(builder, settings=ModelSettings(integrator="rk4", dt=0.01))
target_program = compiler.compile(program)
model = runtime.bind(target_program)
```

`F16System` 是 `@fr.system` 装配定义，`build("Root", cfg)` 创建名为 `Root` 的顶层系统 IR，因此所有变量路径都以 `Root` 开头。完整脚本见 `models/fr_f16/examples/simulate.py`。

## 配置分组

`F16Config.default(enable_ground=False)` 返回默认配置，默认值由 NASA/pyf16 常数换算到 SI：

| 分组 | 类 | 内容 |
| --- | --- | --- |
| 植物常数 | `F16PlantConstants` | 质量、翼展、参考面积、平均气动弦、重心位置与惯量矩阵；`inertia_inv` 由 `model_post_init` 一并算出 |
| 控制限幅 | `F16ControlLimits` | 推力上下限与速率、升降舵 ±25°（60°/s）、副翼 ±21.5°（80°/s）、方向舵 ±30°（120°/s），另有迎角与侧滑角限幅 |
| 初始条件 | `F16InitialCondition` | NED 位置、FRD 机体速度、欧拉角、机体角速度与初始控制；编译后的状态用 `quat` 属性给出的四元数 |
| 风 | `F16WindConfig` | 跑道高度、稳态风速与风向、紊流强度、Dryden 低频风速与高频尺度长度 |
| 地面 | `GroundContactConfig` | 由 JSBSim F-16A 机轮与支柱数据换算，`default(enable_ground=True)` 打开 |
| 不确定度 | `F16UncertaintyConfig` | `relative_limit` 默认 0.5，是质量、惯量、气动系数与推力的统一上界 |
| 传感器噪声 | `F16SensorNoiseConfig` | 23 通道一倍标准差，`flat_std()` 按公开顺序拼接 |
| 大气 | `F16AtmosphereModel` | `"pyf16"`（默认）保留原 F-16 参考大气，`"atmos76"` 改用 std 的 `atmos76` |

`F16Config` 是 pydantic 模型，字段可以直接改后重建系统；想在文件里维护参数时，同样可以构造实例再交给 `F16System.build`。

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
from fly_ruler_core import runtime

from fly_ruler_core import ModelSettings, artifacts, compiler, targets

program = compiler.prepare(builder, settings=ModelSettings(integrator="rk4", dt=0.01))
native = runtime.bind(
    compiler.compile(program, target=targets.NativeTarget())
)
```

## 边界与常见坑

| 情况 | 说明 |
| --- | --- |
| 切换 `atmosphere` | `pyf16` 与 `atmos76` 两套参考各自独立，改默认大气要同步覆盖两者的期望值 |
| 打开地面接触 | 必须用 `F16Config.default(enable_ground=True)`，否则系统里不会挂地面块 |
| 缩放与构型 | F-16 模型没有缩比开关，尺度由 `F16PlantConstants` 里的质量、面积与惯量直接决定 |
| JAX 与高精度参考有差异 | JAX 默认使用 float32；参考若要求 float64，则在首次导入 JAX 前于 `JaxRuntimePolicy` 中显式启用 x64 |
| 配平示例 | `just example-trim` 内部用 CasADi，NumPy 或 JAX 编译的模型不能配平 |

## 这一章用到的 API

- [`compiler.prepare`、`compiler.compile`、`ModelSettings`](/api/core/compiler/index)：编译入口与步长、积分器设置
- [`targets`](/api/core/targets)：三个后端目标与 `NativeTarget`
- [`configure_jax_runtime`、`JaxRuntimePolicy`](/api/core/runtime/jax_config)：JAX 平台与 x64
- [`F16Config`](/api/f16/config)：配置分组与默认值
- [`F16System`](/api/f16/system)：装配入口与变量路径前缀

## 相关页面

- [初值、输入与参数](/guide/components/f16/02-state-input)：下一步给模型喂数据
- [f16 实现](/dev/components/f16/01-architecture)：装配与语义边界
- [f16 组件](/guide/components/f16)：回到概览

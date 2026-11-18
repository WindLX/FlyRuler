# 配平、线性化与后端对比

配平与线性化都要在符号后端上做。这一章给出 CasADi 编译、`TrimSpec` 的约束写法、线性化取矩阵的方式，以及跨后端一致性检查的做法。

## 最小可运行

```python
import fly_ruler_core as fr
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_std.runtime.linearize import LinearizationSolver, LinearizationSpec
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec
from fr_f16 import F16Config, F16System, F16InitialCondition, build_initial_state, build_input

cfg = F16Config.default()
initial = F16InitialCondition()
builder = F16System.build("Root", cfg)
if not isinstance(builder, ModelDeclaration):
    raise TypeError("expected top-level F-16 declaration")

program = fr.compiler.prepare(builder, settings=fr.ModelSettings(integrator="rk4", dt=0.01))
target_program = fr.compiler.compile(program, target=fr.targets.casadi)
model = fr.runtime.bind(target_program)
x0 = build_initial_state(model, cfg, initial=initial)
u0 = build_input(model, initial.control)
p0 = model.p.default()
x_guess = model.x.read(x0, by="path")
u_guess = model.u.read(u0, by="path")
p_guess = model.p.read(p0, by="path")
```

`TrimResult` 给的是扁平数组，用 `model.x.read(trim.x_opt, by="path")` 与 `model.u.read(trim.u_opt, by="path")` 转成按路径的字典。完整流程见 `models/fr_f16/examples/trim_linearize.py`。

## 配平规格

`TrimSpec` 的所有键都是完整路径，不接受短名称。约束分成固定值、导数目标、范围与初猜四类：

| 字段 | 作用 |
| --- | --- |
| `state_value` | 状态固定值，值为 `None` 表示该状态完全自由 |
| `input_value` | 输入固定值，三个输入通道一次给全 |
| `output_value` | 输出固定值，例如固定物理观测或气动力矩 |
| `param_value` | 固定运行参数，例如风速与不确定度 |
| `state_derivative` | 状态导数目标，只有出现的路径才被约束，默认零即稳态 |
| `state_bounds` / `input_bounds` / `output_bounds` | 范围约束，`None` 表示该侧无界 |
| `initial_guess` | 初猜，未指定的欧氏维度零初始化、SO3 状态用单位四元数 |
| `objective_weights` | 目标项权重，键为 `u` 与 `x_dot`，默认各 `1e-2` |
| `solver_name` / `solver_opts` | CasADi NLP 求解器，默认 `ipopt` |

示例里的配平把刚体状态与六个 Dryden 状态钉在初值上，输入三通道全部给定，只要求作动器位置与前缘襟翼状态导数为零：

```python
trim = TrimSolver(
    model,
    TrimSpec(
        param_value={
            path: np.asarray(value).reshape(-1) for path, value in p_guess.items()
        },
        state_value={
            "Root.eom::pos_ned": np.asarray(initial.pos_ned),
            "Root.eom::vel_body": np.asarray(initial.vel_body),
            "Root.eom::quat": np.asarray(initial.quat),
            "Root.eom::omega_body": np.zeros(3),
            "Root.wind.dryden::u_gw": np.zeros(1),
            "Root.wind.dryden::v_gw": np.zeros(2),
            "Root.wind.dryden::w_gw": np.zeros(2),
            "Root.wind.dryden::p_gw": np.zeros(1),
            "Root.wind.dryden::q_gw": np.zeros(1),
            "Root.wind.dryden::r_gw": np.zeros(1),
        },
        input_value={
            "Root::u": np.asarray(initial.control),
            "Root::d": np.zeros(4),
            "Root::n": np.zeros(23),
        },
        state_derivative={
            "Root.actuator::position": np.zeros(4),
            "Root.lef::lef": np.zeros(1),
            "Root.lef::feedback_state": np.zeros(1),
        },
        objective_weights={"u": 1e-8, "x_dot": 1e-2},
    ),
).solve(verbose=False)
```

这里固定刚体飞行状态，仅求作动器与 LEF 内部稳态；整机加速度不受零导数约束。前缘襟翼带自己的状态反馈回路，`state_derivative` 里同时固定 `lef` 与 `feedback_state`，求解器才不会给出内部状态仍在漂移的伪平衡点。收敛后可以回读受约束通道的残差：

```python
xdot_by_path = model.xdot.read(trim.x_dot_opt, by="path")
```

## 线性化

配平点拿到后，用 `LinearizationSpec` 指定工作点与线性化通道。`x_op` 与 `u_op` 都是路径到值的字典：

```python
x_by_path = model.x.read(trim.x_opt, by="path")
u_by_path = model.u.read(trim.u_opt, by="path")

linear = LinearizationSolver(
    model,
    LinearizationSpec(
        x_op={
            path: np.asarray(value).reshape(-1).tolist()
            for path, value in x_by_path.items()
        },
        u_op={
            path: np.asarray(value).reshape(-1).tolist()
            for path, value in u_by_path.items()
        },
        x_keys=[
            "Root.eom::vel_body",
            "Root.eom::omega_body",
            "Root.actuator::position",
            "Root.lef::lef",
        ],
        u_keys=["Root::u"],
        y_keys=["Root::clean_y", "Root::moment_aero"],
    ),
).solve()
print(linear.A.shape, linear.B.shape, linear.C.shape, linear.D.shape)
```

`x_keys` 留哪些状态，A 矩阵就是几阶。只保留刚体速度与角速度得到 6 阶纵横向模型；把作动器位置与前缘襟翼状态一并放进去，A 矩阵多出五个状态，能看出执行机构与襟翼延迟对相位的影响。`x_keys`、`u_keys`、`y_keys` 留空表示全选，另有 `p_override` 覆盖参数、`state_mapping` 做状态到输出的变换。

## 后端对比

NumPy、CasADi、Native 与 JAX 走同一份系统 IR，区别只在编译与运行方式：

```python
import fly_ruler_core as fr
from fly_ruler_core.targets import NativeTarget

program = fr.compiler.prepare(builder, settings=fr.ModelSettings(dt=0.01))
target_program = fr.compiler.compile(program, target=NativeTarget())
native_model = fr.runtime.bind(target_program)
```

`models/fr_f16/examples/backend_compare.py` 逐个后端编译并计一次求值，打印 `max|xdot|` 与 `max|y|` 的相对偏差。JAX 需要先安装可选依赖；该比较示例显式配置 CPU x64，以匹配高精度参考，未安装时脚本跳过该后端。一般 JAX 运行默认使用 float32，FlyRuler 不自动开启 x64。参考轨迹由 `tests/data/pyf16_backend_trajectory.npz` 冻结，`tests/test_backends.py` 覆盖四个后端。

## 产物

`just example-inspect` prepare 后保存 ModelProgram 并启动 Graph，不需要先绑定运行后端。用 `--no-graph` 进行非交互检查，`--no-open-browser` 仅启动服务；默认临时目录在服务退出后清理。`--output /path/to/f16-program` 保留产物，其 `model` 子目录已存在时拒绝覆盖。

```python
saved = fr.artifacts.save(program, output_dir="f16-program")
restored = fr.artifacts.read_program(saved)
model = fr.runtime.bind(fr.compiler.compile(restored, target=fr.targets.numpy))
```

整个目录可搬迁；准备后的模型包含插值表，不依赖源 `.dat` 文件的路径。例程命令为 `just example-trim`、`just example-backends` 和 `just example-inspect --no-graph`。

## 边界与常见坑

| 情况 | 说明 |
| --- | --- |
| 用 NumPy 后端配平 | 配平与线性化需要符号表达式，先编译 CasADi 目标 |
| 用短名称写约束 | `TrimSpec` 只接受完整路径，短名会被判为未知键 |
| 固定量不足 | 状态不固定，求解器会把平衡点推到满足导数为零的任意位置 |
| 前缘襟翼未固定 | 只钉 `lef` 而放开 `feedback_state`，会解出内部回路仍在漂移的点 |
| 线性化维度 | A 的阶数由选中状态的实际切空间维数决定，不是路径条数或存储长度 |
| JAX 后端 | 未安装可选依赖时跳过，跨后端一致性以其余三个为准 |

## 这一章用到的 API

- [`TrimSolver`、`TrimSpec`、`TrimResult`](/api/std/runtime/trim/index)：配平
- [`LinearizationSolver`、`LinearizationSpec`、`LinearizationResult`](/api/std/runtime/linearize/index)：线性化
- [`fr.compiler.prepare`、`fr.compiler.compile`、`ModelSettings`、`NativeTarget`](/api/core/compiler/index)：后端选择
- [`F16Config`](/api/f16/config)：配平所用的配置

## 相关页面

- [地面、风与扰动](/guide/components/f16/04-scenarios)：配平的工况来源
- [排障](/guide/components/f16/06-troubleshooting)：配平不收敛时的检查顺序
- [f16 实现](/dev/components/f16/03-verification)：冻结参考与回归覆盖

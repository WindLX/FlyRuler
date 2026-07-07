# Std Python API

`fly_ruler_std` 的 Python 公开接口。

## `fly_ruler_std.backends`

Backend 类由 `fly_ruler_core` 提供并统一导出：

```python
from fly_ruler_core import NumpyBackend, CasADiBackend, JAXBackend
```

三种数学后端。详见 [后端抽象](/dev/std/backend)。

::: tip JAX 是可选依赖
`JAXBackend` 不会随 `fly-ruler-std` 默认安装。如需使用，请显式安装：

```bash
uv add "fly-ruler-std[jax]"
```

未安装 JAX 时，`JAXBackend` 为 `None`。
:::

## `fly_ruler_std.blocks` — Block 类

### 导入

```python
from fly_ruler_std.blocks.physics import RigidBody6DOF, ConstantGravity, WGS84Gravity
from fly_ruler_std.blocks.wind import SteadyWind, WindShear, DrydenTurbulence
from fly_ruler_std.blocks.continous import StateSpace, TransferFunction, BoundedIntegrator, Derivative, ZeroPole
from fly_ruler_std.blocks.actuator import SimpleActuator
from fly_ruler_std.blocks.discrete import Delay, Memory
```

### API 模式

所有 Block 遵循统一构造：

```python
@fr.system
def MySys():
    block = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), name="plant")
    # 访问端口：
    block.u  # 输入 Signal
    block.y  # 输出 Signal
```

实例化后可通过属性访问端口（如 `block.in_port`、`block.out_port`、`block.x`）。

`BlockClass.Config(param=value, ...)` 返回 Pydantic `BaseModel` 配置对象。

### 参数默认值

所有标准 Block 的参数都声明了默认值。默认策略尽量保持中性且数值安全：

- 物理常量使用常见工程默认值，例如 `g0=9.80665`
- 矩阵模型默认静止系统，`A/B/D=0`，`C` 为可用的矩形单位阵
- 限幅类参数使用较大的有限边界（如 `1.0e12`），避免默认把信号夹到 0
- 会参与除法的参数使用非零默认值，例如质量、惯量、时间常数、翼展

用户仍应在真实模型中用 `model.p.build({...})` 覆盖物理参数；默认值主要用于快速原型、测试和避免缺省参数造成的无意义 warning。缺省时 `model.p.build({})` 会自动填充已声明的默认值。

详见 [Block 总览](/guide/blocks/) 中各 Block 的 Config 和端口定义。

## `fly_ruler_std.libs`

```python
# 大气
from fly_ruler_std.libs.atmosphere import atmos76
atm = atmos76(altitude)  # 返回 AtmResult（density, pressure, temperature, speed_of_sound 等）

# 坐标
from fly_ruler_std.libs.coordinates import (
    Frame, TransformState, CoordinateTransformer,
    body_vel_to_aero, aero_to_body_vel,
    body_vel_to_flight_path,
    ned_position_to_geodetic, geodetic_to_ned_position,
)

# 旋转
from fly_ruler_std.libs.rotation import Quaternion, RotationType

# 线性系统
from fly_ruler_std.libs.linear_system import (
    lqr, place, c2d,
    controllable_canonical_form, tf2ss, ss2tf,
    poles, zeros, is_stable, is_controllable, is_observable,
    similarity_transform, balreal,
    # ... 30+ 函数
)

# 单位
from fly_ruler_std.libs.units import Length, Speed, Mass, Force, Angle, Pressure, Temperature
```

详见 [函数库](/guide/libs/)。

## `fly_ruler_std.runtime`

```python
# Recorder & Loader
from fly_ruler_std.runtime import Recorder, Loader

# Trim
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

# Linearize
from fly_ruler_std.runtime.linearize import LinearizationSolver, LinearizationSpec
```

详见 [运行时工具](/guide/runtime)。

## 积分器

积分器已从 `fly_ruler_std` 迁移到 `fly_ruler_core`。不再有运行时分派的积分器类，改用 `CompilerSpec(integrator="rk4")` 字符串接口：

```python
from fly_ruler_core import Compiler, CompilerSpec, ButcherTableau, get_tableau

tableau = get_tableau("rk4")  # ButcherTableau(order=4, ...)
model = Compiler(
    CompilerSpec(integrator="rk4", dt=0.01, backend="numpy")
).compile(builder, NumpyBackend)
```

可用积分器名称：`"euler"`、`"midpoint"`、`"heun"`、`"bogacki_shampine"`、`"rk4"`、`"dormand_prince5"`、`"dormand_prince8"`（及对应别名）。详见 [积分器与流形状态](/dev/std/integrator)。

## `fly_ruler_std.codegen` — 原生代码生成

将基于 `CasADiBackend` 编译得到的 `CompiledModel` 转换为原生 C++ 模块，消除 Python/CasADi 运行时开销，并可选地通过 OpenMP 实现批量并行执行。

### 导入

```python
from fly_ruler_std.codegen import codegen, CodegenConfig, NativeCompiledModel
```

### 基本用法

```python
from fly_ruler_core import Compiler, CompilerSpec, CasADiBackend
from fly_ruler_std.codegen import codegen, CodegenConfig

# 1. 用 CasADiBackend 构建并编译系统
builder = MySys(name="demo")
model = Compiler(
    CompilerSpec(integrator="rk4", dt=0.01, backend="casadi")
).compile(builder, CasADiBackend)

# 2. 生成原生代码（单样本）
native = codegen(model, CodegenConfig(batch_size=1))

# 3. 调用方式与 CompiledModel 完全一致，但返回 NumPy 数组
x_next, xd_next, y, effects = native.discrete_fn(0.0, x, xd, u, p)
```

### 批量执行（OpenMP）

当 `vectorize=True` 且 `batch_size > 1` 时，原生函数会在内部通过 OpenMP 并行处理多条样本：

```python
native_batch = codegen(
    model,
    CodegenConfig(vectorize=True, batch_size=16, num_threads=4)
)

# x_batch.shape == (16, n_x)
x_next_b, xd_next_b, y_b, effects_b = native_batch.discrete_fn(0.0, x_batch, xd_batch, u_batch, p_batch)
```

### `CodegenConfig`

```python
@dataclass
class CodegenConfig:
    vectorize: bool = False      # 是否启用 OpenMP 批量并行
    batch_size: int = 1          # 每批样本数（vectorize=True 时生效）
    num_threads: int | None = None   # OpenMP 线程数，None 表示 omp_get_max_threads()
    build_type: str = "Release"  # CMake 构建类型
    clean_build: bool = False    # 是否清理构建目录
    cache_dir: Path | None = None    # 编译产物缓存目录，默认 ~/.cache/fly_ruler_codegen
```

缓存机制基于生成 C 源码与配置的内容哈希（SHA-256）。相同模型与配置在首次编译后会被缓存，后续调用直接加载已编译的共享库。

### `NativeCompiledModel`

`codegen()` 返回的 `NativeCompiledModel` 与输入的 `CompiledModel` 字段完全一致：

- `continuous_fn(t, x, xd, u, p)` — 返回 `(xdot, xd_next, y, effects)`
- `discrete_fn(t, x, xd, u, p)` — 返回 `(x_next, xd_next, y, effects)`
- `constrain_fn(t, x, xd, u, p)` — 返回约束后的 `x`
- `plan` — `PyCompiledPlan`

区别在于：

1. `backend` 被替换为 `NumpyBackend`（函数返回 NumPy `ndarray`）。
2. 底层由编译后的 C++ / pybind11 模块执行，而非 CasADi Python 前端。
3. 构建时显式绑定当前运行 `codegen()` 的 Python 解释器（`sys.executable`），避免 CMake 误选系统 Python。

### 跨平台支持

`codegen` 的 CMake 构建流程已适配 Linux、macOS 和 Windows（MSVC / MinGW）：

- Linux / macOS → 生成 `.so` 共享库
- Windows → 生成 `.pyd` 扩展模块，CMake 配置阶段会自动检测 Python 架构并传入 `-A x64`

### 依赖要求

- 系统 PATH 中必须有 `cmake`（用于构建 C++ 扩展）。
- 编译器需支持 C++11 及以上标准。
- 如需 OpenMP 批量并行，编译器需支持 OpenMP。

## 相关页面

- [Core Python API](/api/core-api)
- [Block 总览](/guide/blocks/)
- [函数库](/guide/libs/)

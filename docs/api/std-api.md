# Std Python API

`fly_ruler_std` 的 Python 公开接口。

## `fly_ruler_std.backends`

```python
from fly_ruler_std.backends import NumpyBackend, CasADiBackend, JAXBackend
```

三种数学后端。详见 [后端抽象](/dev/std/backend)。

## `fly_ruler_std.blocks` — Block 类

### 导入

```python
from fly_ruler_std.blocks.physics import RigidBody6DOF, ConstantGravity, WGS84Gravity
from fly_ruler_std.blocks.wind import SteadyWind, WindShear, DrydenTurbulence
from fly_ruler_std.blocks.continous import StateSpace, TransferFunction, Integrator, Derivative, ZeroPole
from fly_ruler_std.blocks.actuator import SimpleActuator
from fly_ruler_std.blocks.connection import Mux, Demux, Selector
from fly_ruler_std.blocks.discrete import Delay, Memory
```

### API 模式

所有 Block 遵循统一构造：

```python
block = system.add_block(
    BlockClass,
    name="unique_name",
    config=BlockClass.Config(param=value, ...),
)
```

实例化后可访问端口：

```python
block.in_port  # Symbol —— 作为连接目标或参数填充键
block.out_port
block.x         # 状态 Symbol
```

`block.config` 返回 Config 对象（如 `StateSpace.Config(xdim=2, udim=1, ydim=1)`）。

详见 [Block 总览](/guide/blocks/) 中各 Block 的 Config 和端口定义。

## `fly_ruler_std.libs`

```python
# 大气
from fly_ruler_std.libs.atmosphere import Atmosphere
atm = Atmosphere.atmos76(backend, altitude)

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
# Recorder
from fly_ruler_std.runtime.record import Recorder

# Trim
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

# Linearize
from fly_ruler_std.runtime.linearize import LinearizationSolver, LinearizationSpec
```

详见 [运行时工具](/guide/runtime)。

## `fly_ruler_std.integrator`

```python
from fly_ruler_std.integrator import EulerIntegrator, MidpointIntegrator, RK4Integrator
```

详见 [积分器与流形约束](/dev/std/integrator)。

## 相关页面

- [Core Python API](/api/core-api)
- [Block 总览](/guide/blocks/)
- [函数库](/guide/libs/)

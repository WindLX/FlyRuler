# fr_quad

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

四旋翼物理模型与使用工具，采用 SI、NED/FRD 和 scalar-first BODY-to-NED 四元数。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`MassConfig`](components/mass.md#massconfig) | 类 | [fr_quad.components.mass](components/mass.md) |
| [`MassProperties`](components/mass.md#massproperties) | 函数 | [fr_quad.components.mass](components/mass.md) |
| [`MotorConfig`](components/rotor.md#motorconfig) | 类 | [fr_quad.components.rotor](components/rotor.md) |
| [`QuadRotorAerodynamics`](components/rotor.md#quadrotoraerodynamics) | 函数 | [fr_quad.components.rotor](components/rotor.md) |
| [`QuadRotorMotor`](components/rotor.md#quadrotormotor) | 函数 | [fr_quad.components.rotor](components/rotor.md) |
| [`RotorLoadsConfig`](components/rotor.md#rotorloadsconfig) | 类 | [fr_quad.components.rotor](components/rotor.md) |
| [`QuadSensor`](components/sensor.md#quadsensor) | 函数 | [fr_quad.components.sensor](components/sensor.md) |
| [`SensorNoiseConfig`](components/sensor.md#sensornoiseconfig) | 类 | [fr_quad.components.sensor](components/sensor.md) |
| [`ExternalWind`](components/wind.md#externalwind) | 函数 | [fr_quad.components.wind](components/wind.md) |
| [`QuadRotorConfig`](config.md#quadrotorconfig) | 类 | [fr_quad.config](config.md) |
| [`load_config`](config.md#load_config) | 函数 | [fr_quad.config](config.md) |
| [`Observation`](init.md#observation) | 类 | [fr_quad.init](init.md) |
| [`build_initial_state`](init.md#build_initial_state) | 函数 | [fr_quad.init](init.md) |
| [`build_input`](init.md#build_input) | 函数 | [fr_quad.init](init.md) |
| [`read_observation`](init.md#read_observation) | 函数 | [fr_quad.init](init.md) |
| [`QuadPaths`](layout.md#quadpaths) | 类 | [fr_quad.layout](layout.md) |
| [`QuadSystem`](system.md#quadsystem) | 函数 | [fr_quad.system](system.md) |
| [`N_DIM`](layout.md#n_dim) | 属性 | [fr_quad.layout](layout.md) |
| [`ROTOR_ORDER`](layout.md#rotor_order) | 属性 | [fr_quad.layout](layout.md) |
| [`U_DIM`](layout.md#u_dim) | 属性 | [fr_quad.layout](layout.md) |
| [`WIND_DIM`](layout.md#wind_dim) | 属性 | [fr_quad.layout](layout.md) |
| [`Y_DIM`](layout.md#y_dim) | 属性 | [fr_quad.layout](layout.md) |
| [`Y_INDEX`](layout.md#y_index) | 属性 | [fr_quad.layout](layout.md) |

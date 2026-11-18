# fr_f16

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 HIFI 物理模型、局部配置与 SI 模型使用入口。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`F16Config`](config.md#f16config) | 类 | [fr_f16.config](config.md) |
| [`F16System`](system.md#f16system) | 函数 | [fr_f16.system](system.md) |
| [`F16InitialCondition`](init.md#f16initialcondition) | 类 | [fr_f16.init](init.md) |
| [`build_initial_state`](init.md#build_initial_state) | 函数 | [fr_f16.init](init.md) |
| [`build_ground_initial_state`](init.md#build_ground_initial_state) | 函数 | [fr_f16.init](init.md) |
| [`build_input`](init.md#build_input) | 函数 | [fr_f16.init](init.md) |
| [`Observation`](init.md#observation) | 类 | [fr_f16.init](init.md) |
| [`read_observation`](init.md#read_observation) | 函数 | [fr_f16.init](init.md) |
| [`F16Paths`](layout.md#f16paths) | 类 | [fr_f16.layout](layout.md) |
| [`U_INDEX`](layout.md#u_index) | 属性 | [fr_f16.layout](layout.md) |
| [`U_DIM`](layout.md#u_dim) | 属性 | [fr_f16.layout](layout.md) |
| [`D_DIM`](layout.md#d_dim) | 属性 | [fr_f16.layout](layout.md) |
| [`Y_INDEX`](layout.md#y_index) | 属性 | [fr_f16.layout](layout.md) |
| [`Y_DIM`](layout.md#y_dim) | 属性 | [fr_f16.layout](layout.md) |
| [`N_DIM`](layout.md#n_dim) | 属性 | [fr_f16.layout](layout.md) |
| [`F16MassConfig`](components/mass.md#f16massconfig) | 类 | [fr_f16.components.mass](components/mass.md) |
| [`F16AeroConfig`](components/aero.md#f16aeroconfig) | 类 | [fr_f16.components.aero](components/aero.md) |
| [`F16ControlLimits`](components/actuator.md#f16controllimits) | 类 | [fr_f16.components.actuator](components/actuator.md) |
| [`F16AtmosphereModel`](components/airdata.md#f16atmospheremodel) | 属性 | [fr_f16.components.airdata](components/airdata.md) |
| [`F16LEFConfig`](components/lef.md#f16lefconfig) | 类 | [fr_f16.components.lef](components/lef.md) |
| [`F16PropulsionConfig`](components/propulsion.md#f16propulsionconfig) | 类 | [fr_f16.components.propulsion](components/propulsion.md) |
| [`F16WindConfig`](components/wind.md#f16windconfig) | 类 | [fr_f16.components.wind](components/wind.md) |
| [`F16SensorNoiseConfig`](components/sensor.md#f16sensornoiseconfig) | 类 | [fr_f16.components.sensor](components/sensor.md) |

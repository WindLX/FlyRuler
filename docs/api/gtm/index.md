# fr_gtm

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

NASA Generic Transport Model（GTM）的 FlyRuler 实现。

本包提供组件配置、GTMSystem、路径目录、直接初值构造、观测解析与配平工具。角度对外使用度（deg），内部动力学使用弧度（rad）；`is_fullscale` 与 `mode` 是编译期配置。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`ActuatorConfig`](config.md#actuatorconfig) | 类 | [fr_gtm.config](config.md) |
| [`AeroConfig`](components/aero.md#aeroconfig) | 类 | [fr_gtm.components.aero](components/aero.md) |
| [`AircraftConfig`](config.md#aircraftconfig) | 类 | [fr_gtm.config](config.md) |
| [`EngineConfig`](components/engine.md#engineconfig) | 类 | [fr_gtm.components.engine](components/engine.md) |
| [`EngineLoadsConfig`](components/engine.md#engineloadsconfig) | 类 | [fr_gtm.components.engine](components/engine.md) |
| [`JetCatThrottleLagConfig`](components/engine.md#jetcatthrottlelagconfig) | 类 | [fr_gtm.components.engine](components/engine.md) |
| [`FirstOrderThrottleLagConfig`](components/engine.md#firstorderthrottlelagconfig) | 类 | [fr_gtm.components.engine](components/engine.md) |
| [`GTMConfig`](config.md#gtmconfig) | 类 | [fr_gtm.config](config.md) |
| [`GTMSystem`](system.md#gtmsystem) | 函数 | [fr_gtm.system](system.md) |
| [`trim`](trim.md) | 模块 | [fr_gtm.trim](trim.md) |
| [`GTMTrimResult`](trim.md#gtmtrimresult) | 类 | [fr_gtm.trim](trim.md) |
| [`init`](init.md) | 模块 | [fr_gtm.init](init.md) |
| [`Initializer`](init.md#initializer) | 类 | [fr_gtm.init](init.md) |
| [`build_input`](init.md#build_input) | 函数 | [fr_gtm.init](init.md) |
| [`sample_disturbance`](init.md#sample_disturbance) | 函数 | [fr_gtm.init](init.md) |
| [`sample_sensor_noise`](init.md#sample_sensor_noise) | 函数 | [fr_gtm.init](init.md) |
| [`read_observation`](init.md#read_observation) | 函数 | [fr_gtm.init](init.md) |
| [`Observation`](init.md#observation) | 类 | [fr_gtm.init](init.md) |
| [`Uncertainty`](init.md#uncertainty) | 类 | [fr_gtm.init](init.md) |
| [`GTMPaths`](layout.md#gtmpaths) | 类 | [fr_gtm.layout](layout.md) |
| [`U_INDEX`](layout.md#u_index) | 属性 | [fr_gtm.layout](layout.md) |
| [`U_DIM`](layout.md#u_dim) | 属性 | [fr_gtm.layout](layout.md) |
| [`D_INDEX`](layout.md#d_index) | 属性 | [fr_gtm.layout](layout.md) |
| [`D_DIM`](layout.md#d_dim) | 属性 | [fr_gtm.layout](layout.md) |
| [`Y_INDEX`](layout.md#y_index) | 属性 | [fr_gtm.layout](layout.md) |
| [`Y_DIM`](layout.md#y_dim) | 属性 | [fr_gtm.layout](layout.md) |
| [`N_INDEX`](layout.md#n_index) | 属性 | [fr_gtm.layout](layout.md) |
| [`N_DIM`](layout.md#n_dim) | 属性 | [fr_gtm.layout](layout.md) |
| [`Mode`](components/aero.md#mode) | 类 | [fr_gtm.components.aero](components/aero.md) |
| [`SensorConfig`](components/sensor.md#sensorconfig) | 类 | [fr_gtm.components.sensor](components/sensor.md) |
| [`SensorSingleConfig`](components/sensor.md#sensorsingleconfig) | 类 | [fr_gtm.components.sensor](components/sensor.md) |
| [`WindConfig`](components/wind.md#windconfig) | 类 | [fr_gtm.components.wind](components/wind.md) |

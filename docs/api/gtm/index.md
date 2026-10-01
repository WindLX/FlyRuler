# fr_gtm

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

NASA Generic Transport Model（GTM）的 FlyRuler 实现。

本包导出 15 个 pydantic 配置类、状态与控制维度常量、空速角投影助手，以及 25 状态的 `GTMSystem` 根系统和两个初始状态构造函数。角度对外使用度（deg），内部动力学使用弧度（rad）；`is_fullscale` 与 `mode` 是编译期配置。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`ActuatorConfig`](config.md#actuatorconfig) | 类 | [fr_gtm.config](config.md) |
| [`AeroConfig`](config.md#aeroconfig) | 类 | [fr_gtm.config](config.md) |
| [`AeroForceMomentConfig`](config.md#aeroforcemomentconfig) | 类 | [fr_gtm.config](config.md) |
| [`AircraftConfig`](config.md#aircraftconfig) | 类 | [fr_gtm.config](config.md) |
| [`BasicAirframeConfig`](config.md#basicairframeconfig) | 类 | [fr_gtm.config](config.md) |
| [`ControlSurfacesConfig`](config.md#controlsurfacesconfig) | 类 | [fr_gtm.config](config.md) |
| [`DDIM`](constants.md#ddim) | 属性 | [fr_gtm.constants](constants.md) |
| [`DynamicDerivativesConfig`](config.md#dynamicderivativesconfig) | 类 | [fr_gtm.config](config.md) |
| [`EngineConfig`](config.md#engineconfig) | 类 | [fr_gtm.config](config.md) |
| [`GTMConfig`](config.md#gtmconfig) | 类 | [fr_gtm.config](config.md) |
| [`GTMSystem`](system.md#gtmsystem) | 函数 | [fr_gtm.system](system.md) |
| [`Mode`](config.md#mode) | 类 | [fr_gtm.config](config.md) |
| [`NDIM`](constants.md#ndim) | 属性 | [fr_gtm.constants](constants.md) |
| [`PDIM`](constants.md#pdim) | 属性 | [fr_gtm.constants](constants.md) |
| [`ReynoldsConfig`](config.md#reynoldsconfig) | 类 | [fr_gtm.config](config.md) |
| [`SensorConfig`](config.md#sensorconfig) | 类 | [fr_gtm.config](config.md) |
| [`SensorSingleConfig`](config.md#sensorsingleconfig) | 类 | [fr_gtm.config](config.md) |
| [`UDIM`](constants.md#udim) | 属性 | [fr_gtm.constants](constants.md) |
| [`UncertaintyConfig`](config.md#uncertaintyconfig) | 类 | [fr_gtm.config](config.md) |
| [`WindConfig`](config.md#windconfig) | 类 | [fr_gtm.config](config.md) |
| [`XDIM`](constants.md#xdim) | 属性 | [fr_gtm.constants](constants.md) |
| [`YDIM`](constants.md#ydim) | 属性 | [fr_gtm.constants](constants.md) |
| [`airdata_angles_to_proto_radians`](proto_projection.md#airdata_angles_to_proto_radians) | 函数 | [fr_gtm.proto_projection](proto_projection.md) |
| [`build_ground_initial_state`](system.md#build_ground_initial_state) | 函数 | [fr_gtm.system](system.md) |
| [`build_initial_state`](system.md#build_initial_state) | 函数 | [fr_gtm.system](system.md) |

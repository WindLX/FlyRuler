# fr_f16

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler F-16 模型的公开接口。

该包把 HIFI 气动表、执行机构、质量与推力、风扰动和 23 通道传感器组装成 NED/FRD 的 SI 单位模型，对外只暴露配置类、系统装配函数和状态/输入构造函数。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`F16AtmosphereModel`](config.md#f16atmospheremodel) | 属性 | [fr_f16.config](config.md) |
| [`F16Config`](config.md#f16config) | 类 | [fr_f16.config](config.md) |
| [`F16ControlLimits`](config.md#f16controllimits) | 类 | [fr_f16.config](config.md) |
| [`F16InitialCondition`](config.md#f16initialcondition) | 类 | [fr_f16.config](config.md) |
| [`F16PlantConstants`](config.md#f16plantconstants) | 类 | [fr_f16.config](config.md) |
| [`F16SensorNoiseConfig`](config.md#f16sensornoiseconfig) | 类 | [fr_f16.config](config.md) |
| [`F16UncertaintyConfig`](config.md#f16uncertaintyconfig) | 类 | [fr_f16.config](config.md) |
| [`F16WindConfig`](config.md#f16windconfig) | 类 | [fr_f16.config](config.md) |
| [`F16System`](system.md#f16system) | 函数 | [fr_f16.system](system.md) |
| [`build_ground_initial_state`](system.md#build_ground_initial_state) | 函数 | [fr_f16.system](system.md) |
| [`build_initial_state`](system.md#build_initial_state) | 函数 | [fr_f16.system](system.md) |
| [`build_input`](system.md#build_input) | 函数 | [fr_f16.system](system.md) |

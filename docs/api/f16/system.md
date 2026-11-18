# fr_f16.system

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

NED 导航、FRD 机体系下的顶层 SI F-16 植物装配。

标量在前的四元数表示机体相对 NED 的姿态。HIFI 气动消耗空气相对速度与角速度；风成形和刚体方程由 std 负责，而 F-16 专有表、执行机构、质量不确定度、推力和文档化的传感器向量由本包各块负责。

## 公开成员

| 名称                      | 类型 | 定义位置 |
| ------------------------- | ---- | -------- |
| [`F16System`](#f16system) | 函数 | 本页     |

## 定义

<a id="f16system"></a>

### `F16System`

```python
def F16System(cfg: F16Config = _DEFAULT_CONFIG) -> None
```

组装完整的 F-16 植物、扰动与观测。

`u` 为 `[thrust_N, elevator_rad, aileron_rad, rudder_rad]`，`d` 为四通道 Dryden 白噪声激励，`n` 为固定 23 通道 `clean_y/y` 传感器布局的标准化噪声。地面接触只在 `cfg.ground.enabled` 为真时接入。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16Config</code> | <code>_DEFAULT_CONFIG</code> | 完整 F-16 配置，默认使用模块级 <code>_DEFAULT_CONFIG</code>。 |

```python
import fly_ruler_core as fr
from fr_f16 import F16Config, F16System

cfg = F16Config.default()
builder = F16System.build("Root", cfg)
settings = fr.ModelSettings(integrator="rk4", dt=0.01)
program = fr.compiler.prepare(builder, settings=settings)
model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.casadi))
```

实现位置：`models/fr_f16/src/fr_f16/system.py:34`

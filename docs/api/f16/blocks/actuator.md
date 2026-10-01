# fr_f16.blocks.actuator

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

F-16 控制执行机构块。

## 公开成员

| 名称                          | 类型 | 定义位置 |
| ----------------------------- | ---- | -------- |
| [`F16Actuator`](#f16actuator) | 函数 | 本页     |

## 定义

<a id="f16actuator"></a>

### `F16Actuator`

```python
def F16Actuator(limits: F16ControlLimits, name: str = 'actuator') -> fr.BlockHandle
```

创建一阶推力/升降舵/副翼/方向舵执行机构动力学。

通道顺序固定为 `[thrust_N, elevator_rad, aileron_rad, rudder_rad]`。增益、速率限制和位置限制都来自同一份配置，饱和与状态积分交由 std 的 `SimpleActuator`。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>limits</code> | <code>F16ControlLimits</code> | <code>—</code> | 控制限幅配置，含位置上下限 <code>[N, rad, rad, rad]</code>、速率和增益。 |
| <code>name</code> | <code>str</code> | <code>'actuator'</code> | 子系统实例名，默认为 <code>"actuator"</code>。 |

**返回**

| 类型                        | 说明                                         |
| --------------------------- | -------------------------------------------- |
| <code>fr.BlockHandle</code> | std <code>SimpleActuator</code> 子系统句柄。 |

实现位置：`models/fr_f16/src/fr_f16/blocks/actuator.py:11`

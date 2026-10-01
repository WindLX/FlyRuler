# fr_evtol.blocks.actuator

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

eVTOL 执行机构块。

本模块只把控制限幅封装成 std 的四通道 `SimpleActuator`，不含推进、气动力与旋翼控制分配。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`eVTOLActuator`](#evtolactuator) | 函数 | 本页     |

## 定义

<a id="evtolactuator"></a>

### `eVTOLActuator`

```python
def eVTOLActuator(limits: eVTOLControlLimits, name: str = 'actuator') -> fr.BlockHandle
```

创建四通道 SI 执行机构块。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>limits</code> | <code>eVTOLControlLimits</code> | <code>—</code> | 控制限幅配置，提供四通道上下限、速率与增益；通道顺序为 [thrust_N, ele_rad, ail_rad, rud_rad]。 |
| <code>name</code> | <code>str</code> | <code>'actuator'</code> | 块名称，默认 "actuator"。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>fr.BlockHandle</code> | 配置好的 <code>SimpleActuator</code> 实例：维度 4，初始位置为 |
| <code>fr.BlockHandle</code> | [limits.thrust_cmd_limit_bottom, 0, 0, 0]，且不暴露参数。 |

实现位置：`models/fr_evtol/src/fr_evtol/blocks/actuator.py:15`

# fr_gtm.stick_input

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

手柄轴输入归一化助手。

## 公开成员

| 名称                                              | 类型 | 定义位置 |
| ------------------------------------------------- | ---- | -------- |
| [`STICK_VISUAL_MODEL_ID`](#stick_visual_model_id) | 属性 | 本页     |
| [`StickAxes`](#stickaxes)                         | 类   | 本页     |

## 定义

<a id="stick_visual_model_id"></a>

### `STICK_VISUAL_MODEL_ID`

```python
STICK_VISUAL_MODEL_ID = 'boeing_737_800'
```

三维视图中使用的机型标识，与可视化资产目录同名。

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:5`

<a id="stickaxes"></a>

### `StickAxes`

```python
class StickAxes(roll: float = 0.0, pitch: float = 0.0, yaw: float = 0.0, throttle: float | None = None)
```

归一化手柄轴输入。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>roll</code> | <code>float</code> | 滚转轴，范围 [-1, 1]。 |
| <code>pitch</code> | <code>float</code> | 俯仰轴，范围 [-1, 1]。 |
| <code>yaw</code> | <code>float</code> | 偏航轴，范围 [-1, 1]。 |
| <code>throttle</code> | <code>float \| None</code> | 油门轴；为 <code>None</code> 时表示该轴未提供。 |

<a id="stickaxes-roll"></a>

#### `roll`

```python
roll: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:20`

<a id="stickaxes-pitch"></a>

#### `pitch`

```python
pitch: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:21`

<a id="stickaxes-yaw"></a>

#### `yaw`

```python
yaw: float = 0.0
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:22`

<a id="stickaxes-throttle"></a>

#### `throttle`

```python
throttle: float | None = None
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:23`

<a id="stickaxes-__init__"></a>

#### `__init__`

```python
def __init__(roll: float = 0.0, pitch: float = 0.0, yaw: float = 0.0, throttle: float | None = None) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py`

实现位置：`models/fr_gtm/src/fr_gtm/stick_input.py:9`

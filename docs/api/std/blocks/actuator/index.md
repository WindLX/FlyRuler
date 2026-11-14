# fly_ruler_std.blocks.actuator

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

作动器 Block。

## 公开成员

| 名称                                            | 类型 | 定义位置 |
| ----------------------------------------------- | ---- | -------- |
| [`SimpleActuator`](#simpleactuator)             | 函数 | 本页     |
| [`SimpleActuatorConfig`](#simpleactuatorconfig) | 类   | 本页     |

## 定义

<a id="simpleactuator"></a>

### `SimpleActuator`

```python
def SimpleActuator(cfg: SimpleActuatorConfig = _DEFAULT_SIMPLE_ACTUATOR_CONFIG) -> None
```

构造带可选速率与位置限幅的一阶作动器。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>SimpleActuatorConfig</code> | <code>_DEFAULT_SIMPLE_ACTUATOR_CONFIG</code> | 作动器配置，给出维数、增益、限幅与初始位置。 |

> [!NOTE]
>
> 状态 `position` 的导数为 `gain * (command - position)`，输入 `command` 为指令，输出 `position_out` 为当前位置。`cfg.is_trim` 为 `True` 时跳过位置与速率限幅；`cfg.expose_params` 为 `True` 时把增益与限幅声明为运行时参数，否则编译为常量。`initial_position` 是连续状态 `position` 的声明默认值：`model.x.build()` 使用它，显式提供状态值时则以调用方值为准；它不会在运行时重置状态。

```python
@fr.system
def Sys():
    command = fr.input("command", (1,))
    actuator = SimpleActuator("actuator", SimpleActuatorConfig(adim=1))
    command >> actuator.command
    fr.export(position=actuator.position_out)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:65`

<a id="simpleactuatorconfig"></a>

### `SimpleActuatorConfig`

```python
class SimpleActuatorConfig(BaseModel)
```

一阶作动器的编译期配置。

<a id="simpleactuatorconfig-adim"></a>

#### `adim`

```python
adim: int = 1
```

作动器维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:19`

<a id="simpleactuatorconfig-is_trim"></a>

#### `is_trim`

```python
is_trim: bool = False
```

是否为配平模式，为 `True` 时跳过位置与速率限幅。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:21`

<a id="simpleactuatorconfig-expose_params"></a>

#### `expose_params`

```python
expose_params: bool = True
```

是否把增益与限幅声明为运行时可调参数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:25`

<a id="simpleactuatorconfig-gain"></a>

#### `gain`

```python
gain: list[float] | None = None
```

作动器增益向量，为 `None` 时取全 1 默认值。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:30`

<a id="simpleactuatorconfig-rate_limit"></a>

#### `rate_limit`

```python
rate_limit: list[float] | None = None
```

作动器速率上限向量，为 `None` 时取无穷大。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:34`

<a id="simpleactuatorconfig-position_lower"></a>

#### `position_lower`

```python
position_lower: list[float] | None = None
```

作动器位置下限向量，为 `None` 时取负无穷大。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:38`

<a id="simpleactuatorconfig-position_upper"></a>

#### `position_upper`

```python
position_upper: list[float] | None = None
```

作动器位置上限向量，为 `None` 时取正无穷大。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:42`

<a id="simpleactuatorconfig-initial_position"></a>

#### `initial_position`

```python
initial_position: list[float] | None = None
```

作动器初始位置向量，为 `None` 时取 0。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:46`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/actuator/simple.py:16`

# fly_ruler_std.blocks.continous.derivative

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

数值微分 Block。

通过一阶高通滤波器近似微分，传递函数为 `G(s) = s / (tau * s + 1)`。 `tau` 为滤波时间常数，越小微分越精确，但噪声放大越严重。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`DerivativeConfig`](#derivativeconfig) | 类   | 本页     |
| [`Derivative`](#derivative)             | 函数 | 本页     |

## 定义

<a id="derivativeconfig"></a>

### `DerivativeConfig`

```python
class DerivativeConfig(BaseModel)
```

数值微分的编译期配置。

<a id="derivativeconfig-xdim"></a>

#### `xdim`

```python
xdim: int = 1
```

信号维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/derivative.py:15`

<a id="derivativeconfig-tau"></a>

#### `tau`

```python
tau: float = 1e-05
```

滤波时间常数，必须为正数，越小微分越精确。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/derivative.py:17`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/derivative.py:12`

<a id="derivative"></a>

### `Derivative`

```python
def Derivative(cfg: DerivativeConfig = _DEFAULT_CONFIG)
```

构造带一阶低通滤波的数值微分 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>DerivativeConfig</code> | <code>_DEFAULT_CONFIG</code> | 微分配置，<code>xdim</code> 为信号维数，<code>tau</code> 为滤波时间常数。 |

> [!NOTE]
>
> 传递函数为 `G(s) = s / (tau * s + 1)`。输入 `u` 为待微分信号，状态 `x` 为滤波器内部状态，输出 `dy` 为滤波后的微分值，参数 `tau` 为时间常数。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    derivative = Derivative(DerivativeConfig(xdim=1), name="derivative")
    u >> derivative.u
    fr.export(dy=derivative.dy)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/derivative.py:26`

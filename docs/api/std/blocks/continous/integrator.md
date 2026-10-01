# fly_ruler_std.blocks.continous.integrator

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

有界积分器 Block。

把状态导数积分成状态，并在积分后按上下限裁剪状态取值。

## 公开成员

| 名称                                                  | 类型 | 定义位置 |
| ----------------------------------------------------- | ---- | -------- |
| [`BoundedIntegratorConfig`](#boundedintegratorconfig) | 类   | 本页     |
| [`BoundedIntegrator`](#boundedintegrator)             | 函数 | 本页     |

## 定义

<a id="boundedintegratorconfig"></a>

### `BoundedIntegratorConfig`

```python
class BoundedIntegratorConfig(BaseModel)
```

有界积分器的编译期配置。

<a id="boundedintegratorconfig-xdim"></a>

#### `xdim`

```python
xdim: int = 1
```

状态向量维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/integrator.py:20`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/integrator.py:17`

<a id="boundedintegrator"></a>

### `BoundedIntegrator`

```python
def BoundedIntegrator(cfg: BoundedIntegratorConfig = _DEFAULT_CONFIG)
```

构造带状态上下限约束的有界积分器 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>BoundedIntegratorConfig</code> | <code>_DEFAULT_CONFIG</code> | 积分器配置，<code>xdim</code> 为状态向量维数。 |

> [!NOTE]
>
> 输入 `xdot` 为状态导数，状态 `x` 经 `fr.dynamics` 积分，输出 `x_out` 为状态值。参数 `upper_limit` 与 `lower_limit` 为状态上下限，默认分别为正、负无穷大；约束在积分后把 `x` 裁剪到区间内。

```python
@fr.system
def Sys():
    xdot = fr.input("xdot", (1,))
    cfg = BoundedIntegratorConfig(xdim=1)
    integrator = BoundedIntegrator(cfg, name="integrator")
    xdot >> integrator.xdot
    fr.export(x=integrator.x_out)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/integrator.py:27`

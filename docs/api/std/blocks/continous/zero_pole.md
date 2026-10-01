# fly_ruler_std.blocks.continous.zero_pole

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

零极点形式 Block。

先把零极点形式展开为传递函数系数，再以可控规范型实现，形式为 `H(s) = k * prod(s - zi) / prod(s - pj)`。

## 公开成员

| 名称                                | 类型 | 定义位置 |
| ----------------------------------- | ---- | -------- |
| [`ZeroPoleConfig`](#zeropoleconfig) | 类   | 本页     |
| [`ZeroPole`](#zeropole)             | 函数 | 本页     |

## 定义

<a id="zeropoleconfig"></a>

### `ZeroPoleConfig`

```python
class ZeroPoleConfig(BaseModel)
```

零极点形式的编译期配置。

<a id="zeropoleconfig-zeros"></a>

#### `zeros`

```python
zeros: list[complex] = []
```

零点位置列表，可为空表示没有零点。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:17`

<a id="zeropoleconfig-poles"></a>

#### `poles`

```python
poles: list[complex] = []
```

极点位置列表，长度决定状态向量维数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:19`

<a id="zeropoleconfig-gain"></a>

#### `gain`

```python
gain: float = 1.0
```

系统增益 `k`，默认 1.0。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:21`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:14`

<a id="zeropole"></a>

### `ZeroPole`

```python
def ZeroPole(cfg: ZeroPoleConfig = _DEFAULT_CONFIG)
```

展开零极点形式后构造传递函数 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>ZeroPoleConfig</code> | <code>_DEFAULT_CONFIG</code> | 零极点配置，<code>zeros</code>、<code>poles</code> 为复零点、复极点，<code>gain</code> 为增益。 |

> [!NOTE]
>
> 传递函数为 `H(s) = k * prod(s - zi) / prod(s - pj)`，系数经 `controllable_canonical_form` 转成状态空间实现。输入 `u` 与输出 `y` 为标量，状态 `x` 维数为 `len(poles)`。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    cfg = ZeroPoleConfig(poles=[-1.0], gain=2.0)
    zero_pole = ZeroPole(cfg, name="zero_pole")
    u >> zero_pole.u
    fr.export(y=zero_pole.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/zero_pole.py:28`

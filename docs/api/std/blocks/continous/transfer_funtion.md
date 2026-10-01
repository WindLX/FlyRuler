# fly_ruler_std.blocks.continous.transfer_funtion

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

SISO 传递函数 Block。

以可控规范型把传递函数实现为连续状态空间模型，形式为 `H(s) = (b0 s^n + ... + bn) / (s^n + a1 s^{n-1} + ... + an)`。

## 公开成员

| 名称                                                | 类型 | 定义位置 |
| --------------------------------------------------- | ---- | -------- |
| [`TransferFunctionConfig`](#transferfunctionconfig) | 类   | 本页     |
| [`TransferFunction`](#transferfunction)             | 函数 | 本页     |

## 定义

<a id="transferfunctionconfig"></a>

### `TransferFunctionConfig`

```python
class TransferFunctionConfig(BaseModel)
```

SISO 传递函数的编译期配置。

<a id="transferfunctionconfig-num"></a>

#### `num`

```python
num: list[float] = ...
```

分子系数 `[b0, b1, ..., bn]`，至少一个元素，首项对应最高次。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:17`

<a id="transferfunctionconfig-den"></a>

#### `den`

```python
den: list[float] = ...
```

分母系数 `[1, a1, ..., an]`，至少两个元素，首项约定为 1。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:21`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:14`

<a id="transferfunction"></a>

### `TransferFunction`

```python
def TransferFunction(cfg: TransferFunctionConfig = _DEFAULT_CONFIG)
```

按可控规范型构造 SISO 传递函数 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>TransferFunctionConfig</code> | <code>_DEFAULT_CONFIG</code> | 传递函数配置，<code>num</code> 与 <code>den</code> 为分子、分母系数。 |

> [!NOTE]
>
> `H(s) = num(s) / den(s)`，经 `controllable_canonical_form` 转成状态空间实现。输入 `u` 与输出 `y` 为标量，状态 `x` 维数为 `len(den) - 1`，参数 `A`、`B`、`C`、`D` 为实现矩阵。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    cfg = TransferFunctionConfig(num=[0.0, 1.0], den=[1.0, 1.0])
    transfer = TransferFunction(cfg, name="transfer")
    u >> transfer.u
    fr.export(y=transfer.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/transfer_funtion.py:30`

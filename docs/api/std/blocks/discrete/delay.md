# fly_ruler_std.blocks.discrete.delay

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

N 步离散延迟 Block 及其配置。

## 公开成员

| 名称                          | 类型 | 定义位置 |
| ----------------------------- | ---- | -------- |
| [`DelayConfig`](#delayconfig) | 类   | 本页     |
| [`Delay`](#delay)             | 函数 | 本页     |

## 定义

<a id="delayconfig"></a>

### `DelayConfig`

```python
class DelayConfig(BaseModel)
```

离散延迟的编译期配置。

<a id="delayconfig-steps"></a>

#### `steps`

```python
steps: int = 1
```

延迟步数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:20`

<a id="delayconfig-shape"></a>

#### `shape`

```python
shape: tuple[int,] | tuple[int, int] = (1
```

输入信号形状，支持一维或二维且各维为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:22`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:17`

<a id="delay"></a>

### `Delay`

```python
def Delay(cfg: DelayConfig = _DEFAULT_DELAY_CONFIG)
```

构造用移位寄存器实现 N 步延迟的离散 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>DelayConfig</code> | <code>_DEFAULT_DELAY_CONFIG</code> | 延迟配置，<code>steps</code> 为延迟步数，<code>shape</code> 为输入信号形状。 |

> [!NOTE]
>
> 离散状态 `buffer` 形状为 `(steps, prod(shape))`，输入 `u` 形状为 `shape`。每个采样步把输入移入队首、整体后移一位，输出 `y` 取队尾元素并恢复成 `shape`。参数 `initial_value` 提供缓冲区初值。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    delay = Delay(DelayConfig(shape=(1,), steps=2), name="delay")
    u >> delay.u
    fr.export(y=delay.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:31`

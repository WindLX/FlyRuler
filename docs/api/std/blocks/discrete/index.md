# fly_ruler_std.blocks.discrete

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

离散时间 Block。

## 公开成员

| 名称                            | 类型 | 定义位置 |
| ------------------------------- | ---- | -------- |
| [`Delay`](#delay)               | 函数 | 本页     |
| [`DelayConfig`](#delayconfig)   | 类   | 本页     |
| [`Memory`](#memory)             | 函数 | 本页     |
| [`MemoryConfig`](#memoryconfig) | 类   | 本页     |

## 定义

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

<a id="memory"></a>

### `Memory`

```python
def Memory(cfg: MemoryConfig = _DEFAULT_MEMORY_CONFIG)
```

构造输出上一采样步输入的单步记忆元。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>MemoryConfig</code> | <code>_DEFAULT_MEMORY_CONFIG</code> | 记忆元配置，<code>shape</code> 为输入信号形状。 |

> [!NOTE]
>
> 离散状态 `mem` 与输入 `input` 同形。每个采样步把当前输入写入 `mem`，输出 `output` 为写入前的值。参数 `initial_value` 提供初始记忆值。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    mem = Memory(MemoryConfig(shape=(1,)), name="mem")
    u >> mem.input
    fr.export(y=mem.output)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:28`

<a id="memoryconfig"></a>

### `MemoryConfig`

```python
class MemoryConfig(BaseModel)
```

单步记忆元的编译期配置。

<a id="memoryconfig-shape"></a>

#### `shape`

```python
shape: tuple[int,] | tuple[int, int] = (1
```

输入信号形状，支持一维或二维且各维为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:19`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:16`

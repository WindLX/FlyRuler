# fly_ruler_std.blocks.discrete

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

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
def Delay(cfg: DelayConfig = _DEFAULT_DELAY_CONFIG) -> None
```

构造用移位寄存器实现 N 步延迟的离散 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>DelayConfig</code> | <code>_DEFAULT_DELAY_CONFIG</code> | 延迟配置，<code>steps</code> 为延迟步数，<code>shape</code> 为输入信号形状。 |

> [!NOTE]
>
> 离散状态 `buffer` 形状为 `(steps, prod(shape))`，输入 `u` 形状为 `shape`。每个采样步把输入移入队首、整体后移一位，输出 `y` 取队尾元素并恢复成 `shape`。`initial_value` 是每个缓冲区行的初值；初态按 `(steps, prod(shape))` 展开并重复该行。它是离散状态默认值， `model.xd.build()` 使用它，显式提供 `buffer` 时则以调用方值为准；它不会在运行时重置状态。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    delay = Delay("delay", DelayConfig(shape=(1,), steps=2))
    u >> delay.u
    fr.export(y=delay.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:53`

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
shape: tuple[int,] | tuple[int, int] = (1,)
```

输入信号形状，支持一维或二维且各维为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:22`

<a id="delayconfig-initial_value"></a>

#### `initial_value`

```python
initial_value: list[float] | list[list[float]] | None = None
```

每个延迟步的输入形状初值；`None` 表示全零。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:26`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/delay.py:17`

<a id="memory"></a>

### `Memory`

```python
def Memory(cfg: MemoryConfig = _DEFAULT_MEMORY_CONFIG) -> None
```

构造输出上一采样步输入的单步记忆元。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>MemoryConfig</code> | <code>_DEFAULT_MEMORY_CONFIG</code> | 记忆元配置，<code>shape</code> 为输入信号形状，<code>sample_at</code> 选择候选采样阶段。 |

> [!NOTE]
>
> 离散状态 `mem` 与输入 `input` 同形。每个采样步把当前输入写入 `mem`，输出 `output` 为写入前的值。`initial_value` 是离散状态 `mem` 的声明默认值：`model.xd.build()` 使用它，显式提供 `mem` 状态值时则以调用方值为准；它不会在运行时重置状态。默认 `sample_at="end"` 采样积分端点输入；`"start"` 采样步初输入。两者都在积分后提交，整个 RK 区间及返回输出始终读取旧记忆值。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    mem = Memory("mem", MemoryConfig(shape=(1,)))
    u >> mem.input
    fr.export(y=mem.output)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:56`

<a id="memoryconfig"></a>

### `MemoryConfig`

```python
class MemoryConfig(BaseModel)
```

单步记忆元的编译期配置。

<a id="memoryconfig-shape"></a>

#### `shape`

```python
shape: tuple[int,] | tuple[int, int] = (1,)
```

输入信号形状，支持一维或二维且各维为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:22`

<a id="memoryconfig-initial_value"></a>

#### `initial_value`

```python
initial_value: list[float] | list[list[float]] | None = None
```

离散状态初值，必须与 `shape` 完全一致；`None` 表示全零。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:26`

<a id="memoryconfig-sample_at"></a>

#### `sample_at`

```python
sample_at: Literal['start', 'end'] = 'end'
```

候选在主步步初或步末采样，默认步末；均在积分完成后提交。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:31`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/discrete/memory.py:19`

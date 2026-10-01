# fly_ruler_std.blocks.discrete.memory

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

单步记忆元 Block 及其配置。

## 公开成员

| 名称                            | 类型 | 定义位置 |
| ------------------------------- | ---- | -------- |
| [`MemoryConfig`](#memoryconfig) | 类   | 本页     |
| [`Memory`](#memory)             | 函数 | 本页     |

## 定义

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

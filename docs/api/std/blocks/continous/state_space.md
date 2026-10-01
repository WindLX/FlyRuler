# fly_ruler_std.blocks.continous.state_space

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

线性连续状态空间 Block 及其配置。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`StateSpaceConfig`](#statespaceconfig) | 类   | 本页     |
| [`StateSpace`](#statespace)             | 函数 | 本页     |

## 定义

<a id="statespaceconfig"></a>

### `StateSpaceConfig`

```python
class StateSpaceConfig(BaseModel)
```

线性状态空间模型的编译期配置。

<a id="statespaceconfig-xdim"></a>

#### `xdim`

```python
xdim: int = 1
```

状态向量维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:20`

<a id="statespaceconfig-udim"></a>

#### `udim`

```python
udim: int = 1
```

输入向量维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:22`

<a id="statespaceconfig-ydim"></a>

#### `ydim`

```python
ydim: int = 1
```

输出向量维数，必须为正整数。

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:24`

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:17`

<a id="statespace"></a>

### `StateSpace`

```python
def StateSpace(cfg: StateSpaceConfig = _DEFAULT_STATE_SPACE_CONFIG)
```

构造线性连续状态空间 Block。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>StateSpaceConfig</code> | <code>_DEFAULT_STATE_SPACE_CONFIG</code> | 状态空间配置，给出状态、输入与输出维数。 |

> [!NOTE]
>
> 方程为 `dx = A @ x + B @ u` 与 `y = C @ x + D @ u`。输入 `u` 为控制量，状态 `x` 为系统状态，输出 `y` 为系统输出。参数 `A`、 `B`、`C`、`D` 默认分别为零矩阵、零矩阵、矩形单位阵与零矩阵。

```python
@fr.system
def Sys():
    u = fr.input("u", (1,))
    plant = StateSpace(StateSpaceConfig(xdim=2, udim=1, ydim=1), name="plant")
    u >> plant.u
    fr.export(y=plant.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_std/blocks/continous/state_space.py:31`

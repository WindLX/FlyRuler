# fly_ruler_core.compiler.options

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

CasADi Block 表示选择；不改变调用方的 SX/MX 变量视图。

## 公开成员

| 名称                                | 类型 | 定义位置 |
| ----------------------------------- | ---- | -------- |
| [`CasadiOptions`](#casadioptions)   | 类   | 本页     |
| [`CompileOptions`](#compileoptions) | 类   | 本页     |

## 定义

<a id="casadioptions"></a>

### `CasadiOptions`

```python
class CasadiOptions(block_mode: Literal['auto', 'mx', 'sx'] = 'auto', overrides: Mapping[str, Literal['mx', 'sx']] = dict())
```

控制编译器从原 IR 生成的 Block 函数表示。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>block_mode</code> | <code>Literal['auto', 'mx', 'sx']</code> | <code>'auto'</code> | auto 保留矩阵等结构，只把预算内的纯标量 Block 编为 SX。 mx/sx 强制所有参与执行的 Block 使用相应表示。 |
| <code>overrides</code> | <code>Mapping[str, Literal['mx', 'sx']]</code> | <code>dict()</code> | 完整 Block 实例路径到 mx/sx 的精确覆盖；优先于 block_mode。 不接受 System 路径、通配符或子树继承。 |

<a id="casadioptions-block_mode"></a>

#### `block_mode`

```python
block_mode: Literal['auto', 'mx', 'sx'] = 'auto'
```

Block 默认策略；整机和共享积分装配始终使用 MX。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/options.py:22`

<a id="casadioptions-overrides"></a>

#### `overrides`

```python
overrides: Mapping[str, Literal['mx', 'sx']] = field(default_factory=dict)
```

精确、大小写敏感的 Block 路径覆盖，构造时复制为不可变映射。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/options.py:24`

<a id="casadioptions-__init__"></a>

#### `__init__`

```python
def __init__(block_mode: Literal['auto', 'mx', 'sx'] = 'auto', overrides: Mapping[str, Literal['mx', 'sx']] = dict()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/options.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/options.py:11`

<a id="compileoptions"></a>

### `CompileOptions`

```python
class CompileOptions(prune_unused: bool = True, casadi: CasadiOptions = CasadiOptions())
```

目标代码生成选择；不改变已准备模型的数值设置。

<a id="compileoptions-prune_unused"></a>

#### `prune_unused`

```python
prune_unused: bool = True
```

是否移除不参与公开执行结果的计算。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/options.py:68`

<a id="compileoptions-casadi"></a>

#### `casadi`

```python
casadi: CasadiOptions = field(default_factory=CasadiOptions)
```

CasADi目标的Block表示选择。

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/options.py:70`

<a id="compileoptions-__init__"></a>

#### `__init__`

```python
def __init__(prune_unused: bool = True, casadi: CasadiOptions = CasadiOptions()) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/options.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/compiler/options.py:64`

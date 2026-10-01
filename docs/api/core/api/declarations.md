# fly_ruler_core.api.declarations

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

用户可见的声明函数。

在 `@fr.block` / `@fr.system` 函数体内可用的全部声明函数。所有声明通过 Rust thread-local `CURRENT_BUILDER` 取得当前 builder，直接写入 Rust `PyIrBuilder`，不需要 Python 侧 IR 聚合。

- 在 system 作用域中，`fr.input` 声明系统根输入端口。
- 在 block 作用域中，`fr.input` 声明组件输入端口，`fr.state` / `fr.dstate` / `fr.param` 声明组件的状态与参数。

## 公开成员

| 名称                      | 类型 | 定义位置 |
| ------------------------- | ---- | -------- |
| [`input`](#input)         | 函数 | 本页     |
| [`state`](#state)         | 函数 | 本页     |
| [`dstate`](#dstate)       | 函数 | 本页     |
| [`param`](#param)         | 函数 | 本页     |
| [`output`](#output)       | 函数 | 本页     |
| [`effects`](#effects)     | 函数 | 本页     |
| [`jacobian`](#jacobian)   | 函数 | 本页     |
| [`dynamics`](#dynamics)   | 函数 | 本页     |
| [`next_step`](#next_step) | 函数 | 本页     |
| [`constrain`](#constrain) | 函数 | 本页     |
| [`export`](#export)       | 函数 | 本页     |
| [`connect`](#connect)     | 函数 | 本页     |

## 定义

<a id="input"></a>

### `input`

```python
def input(name: str, dim: Dimension, *, dtype: DType = 'Float', unit: str = '', description: str = '') -> PySignal
```

声明输入端口，作用域决定它是系统根输入还是组件输入。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 端口名称。 |
| <code>dim</code> | <code>Dimension</code> | <code>—</code> | 端口维度，单 int 或 int 的 list/tuple。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | 数据类型，默认 <code>"Float"</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |

**返回**

| 类型                  | 说明                               |
| --------------------- | ---------------------------------- |
| <code>PySignal</code> | 可作为下接线源或表达式的输入信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:41`

<a id="state"></a>

### `state`

```python
def state(name: str, dim: Dimension, *, dtype: DType = 'Float', unit: str = '', description: str = '', manifold: ManifoldType = 'Euclidean') -> PySignal
```

声明连续状态端口，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 状态名称，在同一块内唯一。 |
| <code>dim</code> | <code>Dimension</code> | <code>—</code> | 状态维度，单 int 或 int 的 list/tuple。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | 数据类型，默认 <code>"Float"</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |
| <code>manifold</code> | <code>ManifoldType</code> | <code>'Euclidean'</code> | 状态流形，默认 <code>"Euclidean"</code>。 |

**返回**

| 类型                  | 说明                                                 |
| --------------------- | ---------------------------------------------------- |
| <code>PySignal</code> | 作为 <code>fr.dynamics</code> 键与表达式的状态信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:66`

<a id="dstate"></a>

### `dstate`

```python
def dstate(name: str, dim: Dimension, *, dtype: DType = 'Float', unit: str = '', description: str = '') -> PySignal
```

声明离散状态端口，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 状态名称，在同一块内唯一。 |
| <code>dim</code> | <code>Dimension</code> | <code>—</code> | 状态维度，单 int 或 int 的 list/tuple。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | 数据类型，默认 <code>"Float"</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>PySignal</code> | 作为 <code>fr.next_step</code> 键与表达式的离散状态信号。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:98`

<a id="param"></a>

### `param`

```python
def param(name: str, dim: Dimension | None = None, *, default: DeclValue | None = None, dtype: DType = 'Float', unit: str = '', description: str = '') -> PySignal
```

声明参数端口，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 参数名称，在同一块内唯一。 |
| <code>dim</code> | <code>Dimension \| None</code> | <code>None</code> | 参数维度；省略时从 <code>default</code> 推断，默认 <code>None</code>。 |
| <code>default</code> | <code>DeclValue \| None</code> | <code>None</code> | 参数默认值；与 <code>dim</code> 至少提供一个，默认 <code>None</code>。 |
| <code>dtype</code> | <code>DType</code> | <code>'Float'</code> | 数据类型，默认 <code>"Float"</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |

**返回**

| 类型                  | 说明               |
| --------------------- | ------------------ |
| <code>PySignal</code> | 引用该参数的信号。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>TypeError</code> | <code>dim</code> 与 <code>default</code> 同时省略时抛出。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:123`

<a id="output"></a>

### `output`

```python
def output(name: str, value: DeclValue, *, dim: Dimension | None = None, dtype: DType | None = None, unit: str = '', description: str = '') -> PySignal
```

声明组件输出值，直接写入当前块的 builder。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>name</code> | <code>str</code> | <code>—</code> | 输出名称。 |
| <code>value</code> | <code>DeclValue</code> | <code>—</code> | 输出表达式或字面量。 |
| <code>dim</code> | <code>Dimension \| None</code> | <code>None</code> | 输出维度；省略时从 <code>value</code> 推断，默认 <code>None</code>。 |
| <code>dtype</code> | <code>DType \| None</code> | <code>None</code> | 数据类型；省略时从 <code>value</code> 推断，默认 <code>None</code>。 |
| <code>unit</code> | <code>str</code> | <code>''</code> | 单位文本，默认空字符串。 |
| <code>description</code> | <code>str</code> | <code>''</code> | 说明文本，默认空字符串。 |

**返回**

| 类型                  | 说明                        |
| --------------------- | --------------------------- |
| <code>PySignal</code> | 写入 builder 后的输出信号。 |

```python
fr.output("y", u)
fr.output("z", x + u, dim=(1,))
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:180`

<a id="effects"></a>

### `effects`

```python
def effects(**items: DeclValue) -> None
```

声明按仿真步求值并记录的表达式，块内与系统内均可使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>DeclValue</code> | <code>{}</code> | 关键字参数，名称到表达式值的映射。 |

> [!NOTE]
>
> 块内声明的路径为 `<block>::<name>`，系统内为 `<system>::<name>`；系统 effect 会降为 synthetic Effect Block 参与调度。

```python
fr.effects(energy=0.5 * m * v**2, speed=v)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:223`

<a id="jacobian"></a>

### `jacobian`

```python
def jacobian(*, output: PySignal, wrt: PySignal, name: str | None = None) -> PySignal
```

声明系统级 Jacobian，仅可在 `@fr.system` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>output</code> | <code>PySignal</code> | <code>—</code> | 求导的输出信号。 |
| <code>wrt</code> | <code>PySignal</code> | <code>—</code> | 求导所针对的信号。 |
| <code>name</code> | <code>str \| None</code> | <code>None</code> | 可选的 Jacobian 名称，默认 <code>None</code>。 |

**返回**

| 类型                  | 说明                     |
| --------------------- | ------------------------ |
| <code>PySignal</code> | 表示该 Jacobian 的信号。 |

> [!NOTE]
>
> 查询延迟到完整 SystemIR 可用时求值。Euclidean 信号使用存储坐标，SO3 信号使用与 RKMK 积分器一致的右平凡化切空间约定。

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:241`

<a id="dynamics"></a>

### `dynamics`

```python
def dynamics(items: Mapping[PySignal, DeclValue]) -> None
```

声明连续动力学映射，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>Mapping[PySignal, DeclValue]</code> | <code>—</code> | <code>{状态信号: 右侧表达式}</code> 映射，键必须是 <code>fr.state</code> 的返回值。 |

```python
fr.dynamics({x: -k * x, v: a})
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:259`

<a id="next_step"></a>

### `next_step`

```python
def next_step(items: Mapping[PySignal, DeclValue]) -> None
```

声明离散状态更新映射，仅可在 `@fr.block` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>Mapping[PySignal, DeclValue]</code> | <code>—</code> | <code>{离散状态信号: 下一时刻取值}</code> 映射，键必须是 <code>fr.dstate</code> 的返回值。 |

```python
fr.next_step({counter: counter + 1})
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:273`

<a id="constrain"></a>

### `constrain`

```python
def constrain(items: Mapping[PySignal, DeclValue]) -> None
```

声明状态约束映射，仅可在 `@fr.block` 函数体内使用。

约束在积分后应用，把状态值替换为约束表达式的结果。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>Mapping[PySignal, DeclValue]</code> | <code>—</code> | <code>{状态信号: 约束表达式}</code> 映射，键必须是 <code>fr.state</code> 的返回值。 |

```python
fr.constrain({q: q / fr.math.norm(q)})
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:287`

<a id="export"></a>

### `export`

```python
def export(**items: DeclValue) -> None
```

声明系统输出端口，仅可在 `@fr.system` 函数体内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>items</code> | <code>DeclValue</code> | <code>{}</code> | 关键字参数，输出名称到输出表达式的映射。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>RuntimeError</code> | 不在 <code>@fr.system</code> 作用域内调用时抛出。 |

> [!NOTE]
>
> 返回 `None`，系统函数体不需要 `return` 输出字典。

```python
@fr.system
def MySystem():
    u = fr.input("u", (1,))
    plant = MyBlock(name="plant")
    fr.connect(u, plant.u)
    fr.export(y=plant.y)
    fr.export(err=ref - plant.y)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:308`

<a id="connect"></a>

### `connect`

```python
def connect(src: PySignal, dst: PySignal) -> None
```

把源信号连接到目标端口，仅可在系统作用域内使用。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>src</code> | <code>PySignal</code> | <code>—</code> | 源信号，可以是系统输入、组件输出或表达式。 |
| <code>dst</code> | <code>PySignal</code> | <code>—</code> | 目标端口，必须是组件输入端口。 |

> [!NOTE]
>
> 也可以使用 `>>` 操作符，例如 `u >> plant.u`。

```python
fr.connect(u, plant.u)
fr.connect(plant1.y, plant2.u)
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/api/declarations.py:352`

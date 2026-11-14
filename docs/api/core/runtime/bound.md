# fly_ruler_core.runtime.bound

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

定义由目标绑定创建的执行资源。

## 公开成员

| 名称                            | 类型 | 定义位置 |
| ------------------------------- | ---- | -------- |
| [`BoundProgram`](#boundprogram) | 类   | 本页     |

## 定义

<a id="boundprogram"></a>

### `BoundProgram`

```python
class BoundProgram
```

保存一次绑定创建的执行函数和可选 CasADi 适配。

<a id="boundprogram-functions"></a>

#### `functions`

```python
functions: RuntimeFunctions[ArrayT]
```

绑定后的连续、离散、约束、流与观测函数。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/bound.py:14`

<a id="boundprogram-casadi"></a>

#### `casadi`

```python
casadi: CasadiFunctionSet | None = None
```

保存图的数值及符号适配；非 CasADi 目标为 None。

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/bound.py:16`

实现位置：`packages/fly_ruler/python/fly_ruler_core/runtime/bound.py:10`

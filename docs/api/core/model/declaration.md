# fly_ruler_core.model.declaration

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

封口的 Rust 声明与独立源资产交接。

## 公开成员

| 名称                                    | 类型 | 定义位置 |
| --------------------------------------- | ---- | -------- |
| [`ModelDeclaration`](#modeldeclaration) | 类   | 本页     |

## 定义

<a id="modeldeclaration"></a>

### `ModelDeclaration`

```python
class ModelDeclaration
```

准备阶段的完整输入，不保留 builder 或 Python 回调。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>ir</code> | <code>PySystemIr</code> | <code>—</code> | builder.finalize 返回的只读 Rust IR，含已声明的算子契约。 |
| <code>assets</code> | <code>SourceAssets</code> | <code>—</code> | 封口 IR 实际引用的独立源资产快照。 |
| <code>build_stats</code> | <code>Mapping[str, int]</code> | <code>dict()</code> | 声明预算的只读统计，不影响模型含义。 |

<a id="modeldeclaration-ir"></a>

#### `ir`

```python
ir: PySystemIr
```

只读 Rust 声明；查询得到的 Python 投影与内部结构隔离。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/declaration.py:28`

<a id="modeldeclaration-assets"></a>

#### `assets`

```python
assets: SourceAssets
```

声明拥有的不可写数值资产。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/declaration.py:30`

<a id="modeldeclaration-build_stats"></a>

#### `build_stats`

```python
build_stats: Mapping[str, int] = field(default_factory=dict, compare=False)
```

声明预算统计，不参与模型语义身份。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/declaration.py:33`

<a id="modeldeclaration-name"></a>

#### `name`

```python
name: str
```

返回根系统名。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/declaration.py:43`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/declaration.py:18`

# fly_ruler_core.model.analysis

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

模型准备阶段固定的后端无关表达式根及执行切片。

## 公开成员

| 名称                                | 类型 | 定义位置 |
| ----------------------------------- | ---- | -------- |
| [`ExpressionRoot`](#expressionroot) | 类   | 本页     |
| [`ModelAnalysis`](#modelanalysis)   | 类   | 本页     |

## 定义

<a id="expressionroot"></a>

### `ExpressionRoot`

```python
class ExpressionRoot
```

以所属 Block、根类别和声明名唯一标识逻辑表达式根。

<a id="expressionroot-block_path"></a>

#### `block_path`

```python
block_path: str
```

Block 完整路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/analysis.py:20`

<a id="expressionroot-kind"></a>

#### `kind`

```python
kind: str
```

计划根类别；不同类别的同名根不合并。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/analysis.py:22`

<a id="expressionroot-name"></a>

#### `name`

```python
name: str
```

该类别内的声明名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/analysis.py:24`

<a id="expressionroot-path"></a>

#### `path`

```python
path: str
```

返回便于展示的声明路径；唯一身份还包含 kind。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/analysis.py:28`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/analysis.py:16`

<a id="modelanalysis"></a>

### `ModelAnalysis`

```python
class ModelAnalysis
```

不依赖目标或裁切选项的完整根集合与逐入口依赖切片。

<a id="modelanalysis-roots"></a>

#### `roots`

```python
roots: frozenset[ExpressionRoot]
```

全部逻辑表达式根，不代表低层节点或指令数量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/analysis.py:37`

<a id="modelanalysis-entries"></a>

#### `entries`

```python
entries: Mapping[str, frozenset[ExpressionRoot]]
```

计划入口及其依赖根；不可被目标策略修改。

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/analysis.py:39`

实现位置：`packages/fly_ruler/python/fly_ruler_core/model/analysis.py:33`

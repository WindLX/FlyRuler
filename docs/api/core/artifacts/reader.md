# fly_ruler_core.artifacts.reader

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

按请求读取产物描述、拓扑与文件索引。

## 公开成员

| 名称                                | 类型 | 定义位置 |
| ----------------------------------- | ---- | -------- |
| [`ArtifactReader`](#artifactreader) | 类   | 本页     |

## 定义

<a id="artifactreader"></a>

### `ArtifactReader`

```python
class ArtifactReader
```

按实际消费文件校验的只读产物视图，不导入数值引擎。

<a id="artifactreader-path"></a>

#### `path`

```python
path: Path
```

当前格式manifest.json的绝对路径。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/reader.py:22`

<a id="artifactreader-metadata"></a>

#### `metadata`

```python
metadata: Mapping[str, object]
```

返回元数据的独立副本，不暴露索引持有的可变容器。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/reader.py:34`

<a id="artifactreader-kind"></a>

#### `kind`

```python
kind: ArtifactKind
```

返回打开时确定的产物类型。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/reader.py:39`

<a id="artifactreader-has_file"></a>

#### `has_file`

```python
def has_file(role: str) -> bool
```

查询依赖图是否声明文件角色，不读取文件内容。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>role</code> | <code>str</code> | <code>—</code> | 文件角色名称，例如system_ir或model_info。 |

**返回**

| 类型              | 说明                   |
| ----------------- | ---------------------- |
| <code>bool</code> | 是否存在该角色的声明。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/reader.py:43`

<a id="artifactreader-file"></a>

#### `file`

```python
def file(role: str) -> Path
```

校验唯一角色文件的大小与摘要并返回路径。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>role</code> | <code>str</code> | <code>—</code> | 文件角色名称，可传ArtifactFile枚举。 |

**返回**

| 类型              | 说明                           |
| ----------------- | ------------------------------ |
| <code>Path</code> | 通过完整性校验的唯一文件路径。 |

**异常**

| 类型                           | 说明                               |
| ------------------------------ | ---------------------------------- |
| <code>ValueError</code>        | 文件角色缺失、重复或内容校验失败。 |
| <code>FileNotFoundError</code> | 声明文件在磁盘上缺失。             |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/reader.py:54`

<a id="artifactreader-topology"></a>

#### `topology`

```python
def topology() -> Mapping[str, object]
```

仅读取系统拓扑JSON，不读取计划、载荷或执行后端。

**返回**

| 类型                              | 说明             |
| --------------------------------- | ---------------- |
| <code>Mapping[str, object]</code> | 规范系统IR映射。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/reader.py:74`

<a id="artifactreader-describe"></a>

#### `describe`

```python
def describe() -> Mapping[str, object]
```

仅读取完整部署描述JSON，包含布局、默认值和实际能力。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Mapping[str, object]</code> | 包含settings、spaces、initial_values与实际functions能力的映射。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/reader.py:82`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/reader.py:18`

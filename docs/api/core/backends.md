# fly_ruler_core.backends

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

提供内置生成后端和文件草稿扩展协议。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`ArtifactDraft`](#artifactdraft) | 类 | 本页 |
| [`Backend`](backend_spec.md#backend) | 类 | [fly_ruler_core.backend_spec](backend_spec.md) |
| [`BackendGenerator`](backend_spec.md#backendgenerator) | 类 | [fly_ruler_core.backend_spec](backend_spec.md) |
| [`BackendRuntime`](backend_spec.md#backendruntime) | 类 | [fly_ruler_core.backend_spec](backend_spec.md) |
| [`RuntimeOps`](backend_spec.md#runtimeops) | 类 | [fly_ruler_core.backend_spec](backend_spec.md) |
| [`casadi`](#casadi) | 属性 | 本页 |
| [`jax`](#jax) | 属性 | 本页 |
| [`numpy`](#numpy) | 属性 | 本页 |

## 定义

<a id="artifactdraft"></a>

### `ArtifactDraft`

```python
class ArtifactDraft(files: Mapping[ArtifactFile, Path], metadata: Mapping[str, object] = dict(), report: CompilationReport | None = None)
```

保存暂存目录中生成的文件角色、元数据与诊断。

<a id="artifactdraft-files"></a>

#### `files`

```python
files: Mapping[ArtifactFile, Path]
```

生成文件的角色映射；路径须位于指定暂存目录内。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:207`

<a id="artifactdraft-metadata"></a>

#### `metadata`

```python
metadata: Mapping[str, object] = field(default_factory=dict)
```

目标生成元数据，不含运行函数或实例工作区。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:209`

<a id="artifactdraft-report"></a>

#### `report`

```python
report: CompilationReport | None = None
```

生成这些文件时收集的可选诊断。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:211`

<a id="artifactdraft-__init__"></a>

#### `__init__`

```python
def __init__(files: Mapping[ArtifactFile, Path], metadata: Mapping[str, object] = dict(), report: CompilationReport | None = None) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifacts/types.py:203`

<a id="casadi"></a>

### `casadi`

```python
casadi: Backend[CasadiDMArray] = Backend('casadi', _casadi_codegen, _casadi_runtime)
```

使用 CasADi 方言构建可保存的符号图。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:59`

<a id="jax"></a>

### `jax`

```python
jax: Backend[JaxArray] = Backend('jax', _jax_codegen, _jax_runtime)
```

生成 JAX 数组方言的 Python 源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:57`

<a id="numpy"></a>

### `numpy`

```python
numpy: Backend[NumpyArray] = Backend('numpy', _numpy_codegen, _numpy_runtime)
```

生成 NumPy 数组方言的 Python 源码。

实现位置：`packages/fly_ruler/python/fly_ruler_core/backends.py:55`

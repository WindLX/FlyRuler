# fly_ruler_core.artifact_store

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler 各编译阶段的内部内容寻址存储。

编译器与 CasADi 第二阶段代码生成执行不同的计算，但持久化归属不能在两者之间重复。本模块是键、锁、原子文件发布、清单、校验和验证与依赖加载的唯一边界，阶段顺序为 system -> plan -> backend -> native/project。

每份清单使用 schema v2，除 schema 版本外只含 `kind`、`key`、 `metadata`、`dependencies` 与 `files`；按 kind 区分的配置放在 `metadata` 下。清单最后写入，因此它的存在意味着所有引用文件都已完整，缓存读者不会看到只生成了一半的目录。

`_ArtifactStore` 属于基础设施而非公开 API；用户拿到的是已通过递归校验和依赖验证的不可变 `Artifact`。

## 公开成员

| 名称                                                  | 类型 | 定义位置 |
| ----------------------------------------------------- | ---- | -------- |
| [`SCHEMA_VERSION`](#schema_version)                   | 属性 | 本页     |
| [`PLAN_SCHEMA_VERSION`](#plan_schema_version)         | 属性 | 本页     |
| [`ArrayT`](#arrayt)                                   | 属性 | 本页     |
| [`BackendArtifactSpec`](#backendartifactspec)         | 类   | 本页     |
| [`BackendArtifactLocation`](#backendartifactlocation) | 类   | 本页     |

## 定义

<a id="schema_version"></a>

### `SCHEMA_VERSION`

```python
SCHEMA_VERSION = 2
```

artifact 清单的 schema 版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:36`

<a id="plan_schema_version"></a>

### `PLAN_SCHEMA_VERSION`

```python
PLAN_SCHEMA_VERSION = 4
```

编译计划 artifact 的 schema 版本。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:38`

<a id="arrayt"></a>

### `ArrayT`

```python
ArrayT = TypeVar('ArrayT')
```

后端数组类型变量。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:40`

<a id="backendartifactspec"></a>

### `BackendArtifactSpec`

```python
class BackendArtifactSpec(backend: str, dt: float, integrator: str, so3_integrator: SO3Integrator)
```

后端 artifact 的内容键输入。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>backend</code> | <code>str</code> | <code>—</code> | 后端名称，如 "numpy"、"jax"、"casadi"。 |
| <code>dt</code> | <code>float</code> | <code>—</code> | 离散化步长（秒）。 |
| <code>integrator</code> | <code>str</code> | <code>—</code> | 连续系统积分方法。 |
| <code>so3_integrator</code> | <code>SO3Integrator</code> | <code>—</code> | SO(3) 流形积分方式。 |

<a id="backendartifactspec-backend"></a>

#### `backend`

```python
backend: str
```

后端名称。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:55`

<a id="backendartifactspec-dt"></a>

#### `dt`

```python
dt: float
```

离散化步长（秒）。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:57`

<a id="backendartifactspec-integrator"></a>

#### `integrator`

```python
integrator: str
```

连续系统积分方法。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:59`

<a id="backendartifactspec-so3_integrator"></a>

#### `so3_integrator`

```python
so3_integrator: SO3Integrator
```

SO(3) 流形积分方式。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:61`

<a id="backendartifactspec-__init__"></a>

#### `__init__`

```python
def __init__(backend: str, dt: float, integrator: str, so3_integrator: SO3Integrator) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:44`

<a id="backendartifactlocation"></a>

### `BackendArtifactLocation`

```python
class BackendArtifactLocation(root: Path, system_key: str, plan_key: str, backend_key: str, system_dir: Path, plan_dir: Path, backend_dir: Path)
```

前三个编译阶段由内容派生出的目录。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>root</code> | <code>Path</code> | <code>—</code> | artifact 缓存根目录。 |
| <code>system_key</code> | <code>str</code> | <code>—</code> | 系统 IR 的内容键。 |
| <code>plan_key</code> | <code>str</code> | <code>—</code> | 编译计划的内容键。 |
| <code>backend_key</code> | <code>str</code> | <code>—</code> | 后端产物的内容键。 |
| <code>system_dir</code> | <code>Path</code> | <code>—</code> | 系统阶段的目录。 |
| <code>plan_dir</code> | <code>Path</code> | <code>—</code> | 计划阶段的目录。 |
| <code>backend_dir</code> | <code>Path</code> | <code>—</code> | 后端阶段的目录。 |

<a id="backendartifactlocation-root"></a>

#### `root`

```python
root: Path
```

artifact 缓存根目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:79`

<a id="backendartifactlocation-system_key"></a>

#### `system_key`

```python
system_key: str
```

系统 IR 的内容键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:81`

<a id="backendartifactlocation-plan_key"></a>

#### `plan_key`

```python
plan_key: str
```

编译计划的内容键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:83`

<a id="backendartifactlocation-backend_key"></a>

#### `backend_key`

```python
backend_key: str
```

后端产物的内容键。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:85`

<a id="backendartifactlocation-system_dir"></a>

#### `system_dir`

```python
system_dir: Path
```

系统阶段目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:87`

<a id="backendartifactlocation-plan_dir"></a>

#### `plan_dir`

```python
plan_dir: Path
```

计划阶段目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:89`

<a id="backendartifactlocation-backend_dir"></a>

#### `backend_dir`

```python
backend_dir: Path
```

后端阶段目录。

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:91`

<a id="backendartifactlocation-manifest_path"></a>

#### `manifest_path`

```python
manifest_path: Path
```

返回后端清单路径。

**返回**

| 类型              | 说明                                      |
| ----------------- | ----------------------------------------- |
| <code>Path</code> | 后端目录下的 <code>manifest.json</code>。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:95`

<a id="backendartifactlocation-lock_path"></a>

#### `lock_path`

```python
lock_path: Path
```

返回计划级锁文件路径。

**返回**

| 类型              | 说明                                     |
| ----------------- | ---------------------------------------- |
| <code>Path</code> | 计划目录同级、以计划键命名的锁文件路径。 |

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:104`

<a id="backendartifactlocation-__init__"></a>

#### `__init__`

```python
def __init__(root: Path, system_key: str, plan_key: str, backend_key: str, system_dir: Path, plan_dir: Path, backend_dir: Path) -> None
```

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py`

实现位置：`packages/fly_ruler/python/fly_ruler_core/artifact_store.py:65`

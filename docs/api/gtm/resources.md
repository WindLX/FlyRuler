# fr_gtm.resources

> 本页由 `fr-docs gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

冻结 GTM 气动表的有类型读取与校验。

## 公开成员

| 名称                                        | 类型 | 定义位置 |
| ------------------------------------------- | ---- | -------- |
| [`AeroTableResources`](#aerotableresources) | 类   | 本页     |
| [`load_aero_tables`](#load_aero_tables)     | 函数 | 本页     |

## 定义

<a id="aerotableresources"></a>

### `AeroTableResources`

```python
class AeroTableResources
```

模型私有冻结气动资源。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>reynolds</code> | <code>ReynoldsTables</code> | 高度/马赫数到雷诺数的二维表。 |
| <code>basic_airframe</code> | <code>BasicAirframeTables</code> | 基线机体 C2/C4 系数及各自坐标轴。 |
| <code>control_surfaces</code> | <code>ControlSurfaceTables</code> | 三类舵面增量系数及各自坐标轴。 |
| <code>dynamic_derivatives</code> | <code>DynamicDerivativeTables</code> | 角速率导数系数及各自坐标轴。 |

<a id="aerotableresources-reynolds"></a>

#### `reynolds`

```python
reynolds: ReynoldsTables
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:136`

<a id="aerotableresources-basic_airframe"></a>

#### `basic_airframe`

```python
basic_airframe: BasicAirframeTables
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:137`

<a id="aerotableresources-control_surfaces"></a>

#### `control_surfaces`

```python
control_surfaces: ControlSurfaceTables
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:138`

<a id="aerotableresources-dynamic_derivatives"></a>

#### `dynamic_derivatives`

```python
dynamic_derivatives: DynamicDerivativeTables
```

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:139`

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:125`

<a id="load_aero_tables"></a>

### `load_aero_tables`

```python
def load_aero_tables(path: str | Path) -> AeroTableResources
```

加载 GTM NPZ 气动资源并校验坐标轴、表形状和有限值。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>path</code> | <code>str \| Path</code> | <code>—</code> | <code>aero_tables.npz</code> 文件路径。 |

**返回**

| 类型                            | 说明                                 |
| ------------------------------- | ------------------------------------ |
| <code>AeroTableResources</code> | 校验过且按物理分组组织的气动表资源。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>FileNotFoundError</code> | 文件不存在时由 NumPy 抛出。 |
| <code>ValueError</code> | 坐标轴非法、表格形状不符或数据包含非有限值时抛出。 |
| <code>KeyError</code> | NPZ 缺少必需数组时抛出。 |

实现位置：`models/fr_gtm/src/fr_gtm/resources.py:142`

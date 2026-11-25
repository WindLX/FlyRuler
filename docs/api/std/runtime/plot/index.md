# fly_ruler_std.runtime.plot

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

Python定义曲线、浏览器编辑呈现的交互绘图工具。

## 公开成员

| 名称                            | 类型 | 定义位置 |
| ------------------------------- | ---- | -------- |
| [`View`](#view)                 | 类   | 本页     |
| [`Panel`](#panel)               | 类   | 本页     |
| [`CurveStyle`](#curvestyle)     | 类   | 本页     |
| [`PanelConfig`](#panelconfig)   | 类   | 本页     |
| [`Presentation`](#presentation) | 类   | 本页     |
| [`start`](#start)               | 函数 | 本页     |
| [`serve`](#serve)               | 函数 | 本页     |

## 定义

<a id="view"></a>

### `View`

```python
class View(*, columns: int = 2)
```

使用具名面板构建绘图；没有隐式当前图或坐标轴。

**参数**

| 名称                 | 类型             | 默认值         | 说明             |
| -------------------- | ---------------- | -------------- | ---------------- |
| <code>columns</code> | <code>int</code> | <code>2</code> | 网格列数，1至4。 |

<a id="view-__init__"></a>

#### `__init__`

```python
def __init__(*, columns: int = 2) -> None
```

设置网格列数并初始化空视图。

**参数**

| 名称                 | 类型             | 默认值         | 说明             |
| -------------------- | ---------------- | -------------- | ---------------- |
| <code>columns</code> | <code>int</code> | <code>2</code> | 网格列数，1至4。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:155`

<a id="view-panel"></a>

#### `panel`

```python
def panel(id: str, *, title: str = '', x_label: str = '', y_label: str = '', x_link: str | None = None) -> Panel
```

新增具名面板；重复标识报错。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>id</code> | <code>str</code> | <code>—</code> | 唯一面板标识。 |
| <code>title</code> | <code>str</code> | <code>''</code> | 显示标题。 |
| <code>x_label</code> | <code>str</code> | <code>''</code> | 横轴名称及单位。 |
| <code>y_label</code> | <code>str</code> | <code>''</code> | 左纵轴名称及单位。 |
| <code>x_link</code> | <code>str \| None</code> | <code>None</code> | 可选横轴联动组，同组须使用相同单位。 |

**返回**

| 类型               | 说明                   |
| ------------------ | ---------------------- |
| <code>Panel</code> | 可登记曲线的面板句柄。 |

**异常**

| 类型                    | 说明                     |
| ----------------------- | ------------------------ |
| <code>ValueError</code> | 面板标识重复或配置无效。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:165`

<a id="view-presentation"></a>

#### `presentation`

```python
presentation: Presentation
```

返回独立呈现副本，修改副本不改变View。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:202`

<a id="view-apply"></a>

#### `apply`

```python
def apply(presentation: Presentation) -> None
```

原子应用呈现；缺失曲线失败，新曲线保持原位置与样式。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>presentation</code> | <code>Presentation</code> | <code>—</code> | 不含数据的目标呈现配置。 |

**异常**

| 类型                    | 说明                                          |
| ----------------------- | --------------------------------------------- |
| <code>ValueError</code> | 引用曲线缺失或面板/曲线归属重复；原视图不变。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:206`

<a id="view-snapshot"></a>

#### `snapshot`

```python
def snapshot() -> tuple[Presentation, dict[str, CurveData]]
```

返回独立呈现和只读数组映射，用于固定服务快照。

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[Presentation, dict[str, CurveData]]</code> | 独立呈现及按稳定标识索引的只读曲线数组。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:244`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:148`

<a id="panel"></a>

### `Panel`

```python
class Panel(view: View, id: str)
```

View内的具名面板句柄，通过View.panel创建。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>view</code> | <code>View</code> | <code>—</code> | 所属视图。 |
| <code>id</code> | <code>str</code> | <code>—</code> | 视图内唯一面板标识。 |

<a id="panel-__init__"></a>

#### `__init__`

```python
def __init__(view: View, id: str) -> None
```

绑定所属View与面板标识；通常通过View.panel创建。

**参数**

| 名称              | 类型              | 默认值         | 说明           |
| ----------------- | ----------------- | -------------- | -------------- |
| <code>view</code> | <code>View</code> | <code>—</code> | 所属视图。     |
| <code>id</code>   | <code>str</code>  | <code>—</code> | 面板唯一标识。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:261`

<a id="panel-id"></a>

#### `id`

```python
id = id
```

视图内唯一的面板标识。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:269`

<a id="panel-line"></a>

#### `line`

```python
def line(id: str, *, x: ArrayLike, y: ArrayLike, label: str = '', color_group: str | None = None, color: str | None = None, width: float = 2, line: Literal['solid', 'dashed', 'dotted'] = 'solid', marker: bool = False, step: Literal['start', 'middle', 'end'] | None = None) -> None
```

登记等长一维XY快照，不排序、不插值；NaN/Inf表示断点。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>id</code> | <code>str</code> | <code>—</code> | 全View唯一的稳定曲线标识。 |
| <code>x</code> | <code>ArrayLike</code> | <code>—</code> | 横轴一维数值数组或序列。 |
| <code>y</code> | <code>ArrayLike</code> | <code>—</code> | 等长纵轴数值数组或序列。 |
| <code>label</code> | <code>str</code> | <code>''</code> | 图例与列表显示标签，默认使用id。 |
| <code>color_group</code> | <code>str \| None</code> | <code>None</code> | 可选默认同色分组，不强制后续联动改色。 |
| <code>color</code> | <code>str \| None</code> | <code>None</code> | 显式颜色，覆盖分组默认值。 |
| <code>width</code> | <code>float</code> | <code>2</code> | 线宽，单位为像素。 |
| <code>line</code> | <code>Literal['solid', 'dashed', 'dotted']</code> | <code>'solid'</code> | 实线、虚线或点线。 |
| <code>marker</code> | <code>bool</code> | <code>False</code> | 是否显示样本标记。 |
| <code>step</code> | <code>Literal['start', 'middle', 'end'] \| None</code> | <code>None</code> | 阶梯连接位置，None表示普通折线。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | 所属面板已移除、空或重复标识、数组维度/长度不匹配、样式无效。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:272`

<a id="panel-record_line"></a>

#### `record_line`

```python
def record_line(id: str, *, source: Loader | Recorder, y: str, batch: int | None = None, x: str = 'time', label: str = '', color_group: str | None = None) -> None
```

按完整记录列画线；多batch必须显式选择，内存Recorder无需落盘。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>id</code> | <code>str</code> | <code>—</code> | 全View唯一曲线标识。 |
| <code>source</code> | <code>Loader \| Recorder</code> | <code>—</code> | Loader或内存Recorder。 |
| <code>y</code> | <code>str</code> | <code>—</code> | 完整纵轴列名，向量分量显式选择。 |
| <code>batch</code> | <code>int \| None</code> | <code>None</code> | 轨迹编号；仅单batch记录可省略。 |
| <code>x</code> | <code>str</code> | <code>'time'</code> | 完整横轴列名，默认time。 |
| <code>label</code> | <code>str</code> | <code>''</code> | 显示标签。 |
| <code>color_group</code> | <code>str \| None</code> | <code>None</code> | 默认同色分组。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | batch缺失、不存在或曲线输入无效。 |
| <code>polars.exceptions.ColumnNotFoundError</code> | 指定记录列不存在。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:339`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:253`

<a id="curvestyle"></a>

### `CurveStyle`

```python
class CurveStyle(BaseModel)
```

曲线显示属性；独立于数据和面板归属。

<a id="curvestyle-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(extra='forbid', frozen=True)
```

Pydantic配置：拒绝未知字段并禁止属性重绑定。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:21`

<a id="curvestyle-label"></a>

#### `label`

```python
label: str = ''
```

显示标签，不用作曲线身份。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:23`

<a id="curvestyle-color"></a>

#### `color`

```python
color: str = '#2563eb'
```

实际显示颜色。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:25`

<a id="curvestyle-width"></a>

#### `width`

```python
width: float = 2
```

线宽，单位为像素。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:27`

<a id="curvestyle-line"></a>

#### `line`

```python
line: Literal['solid', 'dashed', 'dotted'] = 'solid'
```

折线样式：solid、dashed或dotted。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:29`

<a id="curvestyle-marker"></a>

#### `marker`

```python
marker: bool = False
```

是否显示样本标记。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:31`

<a id="curvestyle-step"></a>

#### `step`

```python
step: Literal['start', 'middle', 'end'] | None = None
```

阶梯位置；None使用普通折线。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:33`

<a id="curvestyle-visible"></a>

#### `visible`

```python
visible: bool = True
```

曲线是否可见。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:35`

<a id="curvestyle-axis"></a>

#### `axis`

```python
axis: Literal['left', 'right'] = 'left'
```

曲线使用左侧或右侧纵轴。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:37`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:18`

<a id="panelconfig"></a>

### `PanelConfig`

```python
class PanelConfig(BaseModel)
```

面板布局、坐标轴及包含曲线的有序标识。

<a id="panelconfig-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(extra='forbid', frozen=True)
```

Pydantic配置：拒绝未知字段并禁止属性重绑定。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:44`

<a id="panelconfig-id"></a>

#### `id`

```python
id: str
```

视图内唯一面板标识。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:46`

<a id="panelconfig-curves"></a>

#### `curves`

```python
curves: list[str] = []
```

按稳定曲线标识索引的样式，或面板内有序曲线标识。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:48`

<a id="panelconfig-title"></a>

#### `title`

```python
title: str = ''
```

面板标题。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:50`

<a id="panelconfig-x_label"></a>

#### `x_label`

```python
x_label: str = ''
```

横轴名称及单位。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:52`

<a id="panelconfig-y_label"></a>

#### `y_label`

```python
y_label: str = ''
```

左纵轴名称及单位。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:54`

<a id="panelconfig-right_label"></a>

#### `right_label`

```python
right_label: str = ''
```

右纵轴名称及单位。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:56`

<a id="panelconfig-x_link"></a>

#### `x_link`

```python
x_link: str | None = None
```

横轴联动组，None表示独立。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:58`

<a id="panelconfig-legend"></a>

#### `legend`

```python
legend: bool = True
```

是否显示图例。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:60`

<a id="panelconfig-height"></a>

#### `height`

```python
height: int = 340
```

面板高度，单位为像素。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:62`

<a id="panelconfig-x_min"></a>

#### `x_min`

```python
x_min: float | None = None
```

可选横轴下界；对数刻度时必须大于零。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:64`

<a id="panelconfig-x_max"></a>

#### `x_max`

```python
x_max: float | None = None
```

可选横轴上界；对数刻度时必须大于零。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:66`

<a id="panelconfig-y_min"></a>

#### `y_min`

```python
y_min: float | None = None
```

可选左纵轴下界。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:68`

<a id="panelconfig-y_max"></a>

#### `y_max`

```python
y_max: float | None = None
```

可选左纵轴上界。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:70`

<a id="panelconfig-right_min"></a>

#### `right_min`

```python
right_min: float | None = None
```

可选右纵轴下界。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:72`

<a id="panelconfig-right_max"></a>

#### `right_max`

```python
right_max: float | None = None
```

可选右纵轴上界。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:74`

<a id="panelconfig-x_scale"></a>

#### `x_scale`

```python
x_scale: Literal['linear', 'log'] = 'linear'
```

横轴线性或对数刻度。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:76`

<a id="panelconfig-y_scale"></a>

#### `y_scale`

```python
y_scale: Literal['linear', 'log'] = 'linear'
```

左纵轴线性或对数刻度。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:78`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:41`

<a id="presentation"></a>

### `Presentation`

```python
class Presentation(BaseModel)
```

不含数据的最终呈现；可导出为Python对象后应用到新的数组。

<a id="presentation-model_config"></a>

#### `model_config`

```python
model_config = ConfigDict(extra='forbid', frozen=True)
```

Pydantic配置：拒绝未知字段并禁止属性重绑定。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:101`

<a id="presentation-panels"></a>

#### `panels`

```python
panels: list[PanelConfig] = []
```

按显示顺序排列的面板配置。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:103`

<a id="presentation-curves"></a>

#### `curves`

```python
curves: dict[str, CurveStyle] = {}
```

按稳定曲线标识索引的样式，或面板内有序曲线标识。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:105`

<a id="presentation-columns"></a>

#### `columns`

```python
columns: int = 2
```

网格列数，范围为1至4。

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:107`

<a id="presentation-python"></a>

#### `python`

```python
def python() -> str
```

导出可读Python构造代码，不包含数据或分析脚本。

**返回**

| 类型             | 说明                                             |
| ---------------- | ------------------------------------------------ |
| <code>str</code> | 可保存并导入的Python源码，定义presentation变量。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:119`

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/model.py:98`

<a id="start"></a>

### `start`

```python
def start(view: View, *, host: str = '127.0.0.1', port: int = 0, open_browser: bool = True, print_url: bool = True) -> _WebServer
```

后台启动固定快照，服务就绪后返回url/close/上下文句柄。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>view</code> | <code>View</code> | <code>—</code> | 已登记曲线的View，启动时冻结快照。 |
| <code>host</code> | <code>str</code> | <code>'127.0.0.1'</code> | 监听地址，默认仅本机。 |
| <code>port</code> | <code>int</code> | <code>0</code> | 监听端口，0由系统分配，固定端口冲突直接报错。 |
| <code>open_browser</code> | <code>bool</code> | <code>True</code> | 就绪后是否打开浏览器。 |
| <code>print_url</code> | <code>bool</code> | <code>True</code> | 是否向标准错误输出启动提示和就绪后的实际访问地址。 |

**返回**

| 类型                    | 说明                                           |
| ----------------------- | ---------------------------------------------- |
| <code>_WebServer</code> | 具有url、close与上下文管理能力的就绪服务句柄。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/server.py:15`

<a id="serve"></a>

### `serve`

```python
def serve(view: View, *, host: str = '127.0.0.1', port: int = 18000, open_browser: bool = True, print_url: bool = True) -> None
```

阻塞查看，Ctrl+C释放服务并返回，不退出调用进程。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>view</code> | <code>View</code> | <code>—</code> | 已登记曲线的View，启动时冻结快照。 |
| <code>host</code> | <code>str</code> | <code>'127.0.0.1'</code> | 监听地址，默认仅本机。 |
| <code>port</code> | <code>int</code> | <code>18000</code> | 监听端口，0由系统分配，固定端口冲突直接报错。 |
| <code>open_browser</code> | <code>bool</code> | <code>True</code> | 就绪后是否打开浏览器。 |
| <code>print_url</code> | <code>bool</code> | <code>True</code> | 是否向标准错误输出启动提示和就绪后的实际访问地址。 |

实现位置：`packages/fly_ruler/python/fly_ruler_std/runtime/plot/server.py:45`

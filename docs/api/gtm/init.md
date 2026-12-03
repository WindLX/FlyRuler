# fr_gtm.init

> 本页由 `fr-docs-dev gen-api` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

从物理初值构造 GTM 向量、外部噪声与可读观测。

## 公开成员

| 名称                                          | 类型 | 定义位置 |
| --------------------------------------------- | ---- | -------- |
| [`init`](#init)                               | 函数 | 本页     |
| [`Initializer`](#initializer)                 | 类   | 本页     |
| [`build_input`](#build_input)                 | 函数 | 本页     |
| [`sample_disturbance`](#sample_disturbance)   | 函数 | 本页     |
| [`sample_sensor_noise`](#sample_sensor_noise) | 函数 | 本页     |
| [`read_observation`](#read_observation)       | 函数 | 本页     |
| [`Observation`](#observation)                 | 类   | 本页     |
| [`Uncertainty`](#uncertainty)                 | 类   | 本页     |

## 定义

<a id="init"></a>

### `init`

```python
def init(model: RuntimeInstance[T], cfg: GTMConfig, *, position: Vector = (0.0, 0.0, -1000.0), airdata: Vector = (0.0, 0.0, 100.0), euler: Vector = (0.0, 0.0, 0.0), command: Vector = (0.0, 0.0, 0.0, 40.0), wind: Vector = (0.0, 0.0, 0.0), uncertainty: Uncertainty | None = None, rates: Vector = (0.0, 0.0, 0.0), paths: GTMPaths = ROOT_PATHS) -> tuple[T, T, T, T]
```

把位置、气流、姿态、命令和参数直接转换为 x、xd、u、p。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 与 cfg 对应的编译模型，返回值保留该后端的数组类型。 |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | 生产模型配置，决定发动机滞后状态的阶数和配平映射。 |
| <code>position</code> | <code>Vector</code> | <code>(0.0, 0.0, -1000.0)</code> | NED (x,y,z)，m，高度为 -z。 |
| <code>airdata</code> | <code>Vector</code> | <code>(0.0, 0.0, 100.0)</code> | (alpha_deg,beta_deg,VTAS_mps)，TAS 不小于零。 |
| <code>euler</code> | <code>Vector</code> | <code>(0.0, 0.0, 0.0)</code> | (phi,theta,psi)，deg。 |
| <code>command</code> | <code>Vector</code> | <code>(0.0, 0.0, 0.0, 40.0)</code> | 三个实际舵面初值和命令（deg），以及油门初值和命令（%）。 |
| <code>wind</code> | <code>Vector</code> | <code>(0.0, 0.0, 0.0)</code> | (参考风速m/s,风来自方向deg,湍流等级)，风向转为参数中的 rad。 |
| <code>uncertainty</code> | <code>Uncertainty \| None</code> | <code>None</code> | 运行时相对增量，省略的项使用模型参数默认值。 |
| <code>rates</code> | <code>Vector</code> | <code>(0.0, 0.0, 0.0)</code> | 初始机体系 (p,q,r)，deg/s。 |
| <code>paths</code> | <code>GTMPaths</code> | <code>ROOT_PATHS</code> | 默认 Root，也可指向嵌套实例。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[T, T, T, T]</code> | (x,xd,u,p)，噪声和 Dryden 状态为零。初始化不是飞行配平。 |

**异常**

| 类型                    | 说明                                      |
| ----------------------- | ----------------------------------------- |
| <code>ValueError</code> | 初值形状不匹配、包含非有限值或 TAS 为负。 |

> [!NOTE]
>
> v_air=VTAS*[cos(alpha)cos(beta),sin(beta),sin(alpha)cos(beta)]。给定姿态/高度/参数后，读取现有 Wind effects 的稳态风，再令v_body=v_air+wind_body，不复制风切变公式。零速气流角沿用模型正则化约定。其他子系统状态使用 model.x 的默认值；不裁剪调用方提供的命令。

实现位置：`models/fr_gtm/src/fr_gtm/init.py:290`

<a id="initializer"></a>

### `Initializer`

```python
class Initializer(model: RuntimeInstance[T], cfg: GTMConfig, *, paths: GTMPaths = ROOT_PATHS)
```

预编译的后端原生初值构造器；可在外部套 JAX jit/vmap/jacfwd。

> [!NOTE]
>
> 在 JAX 变换外构造一次，调用时不转 NumPy、不抽取 Python float、不生成随机数。输入须有限且 TAS 非负；该原生路径只做静态形状/参数名称检查。需要数值校验的普通脚本使用 init。

**运算符**

| 运算符 | 方法 | 说明 |
| --- | --- | --- |
| <code>()</code> | <code>&#95;&#95;call&#95;&#95;</code> | 从原生数组或普通数值序列构造 x/xd/u/p。 |

<a id="initializer-__init__"></a>

#### `__init__`

```python
def __init__(model: RuntimeInstance[T], cfg: GTMConfig, *, paths: GTMPaths = ROOT_PATHS) -> None
```

绑定生产模型与配置并编译共享运动学图。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 生产模型，输入输出保持其后端类型。 |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | 与生产模型一致的配置。 |
| <code>paths</code> | <code>GTMPaths</code> | <code>ROOT_PATHS</code> | 生产实例路径目录。 |

**异常**

| 类型                    | 说明                                       |
| ----------------------- | ------------------------------------------ |
| <code>ValueError</code> | 模型不是支持的 NumPy、CasADi 或 JAX 后端。 |

实现位置：`models/fr_gtm/src/fr_gtm/init.py:164`

实现位置：`models/fr_gtm/src/fr_gtm/init.py:155`

<a id="build_input"></a>

### `build_input`

```python
def build_input(model: RuntimeInstance[T], command: Vector | T, *, d: Vector | T | None = None, n: Vector | T | None = None, paths: GTMPaths = ROOT_PATHS) -> T
```

按路径打包命令、Dryden 激励和传感器噪声；省略的噪声置零。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 目标后端的编译模型。 |
| <code>command</code> | <code>Vector \| T</code> | <code>—</code> | [升降舵deg,副翼deg,方向舵deg,油门%]。 |
| <code>d</code> | <code>Vector \| T \| None</code> | <code>None</code> | 四路风激励，默认零。 |
| <code>n</code> | <code>Vector \| T \| None</code> | <code>None</code> | 17 路标准化传感器噪声，默认零。 |
| <code>paths</code> | <code>GTMPaths</code> | <code>ROOT_PATHS</code> | 模型实例前缀。 |

**返回**

| 类型           | 说明                                            |
| -------------- | ----------------------------------------------- |
| <code>T</code> | 目标后端的完整 u 向量，不生成随机数或裁剪命令。 |

> [!NOTE]
>
> JAX 输入保留原生数组，支持 jit/vmap，调用方保证数值有限；其他后端执行主机数值校验。

实现位置：`models/fr_gtm/src/fr_gtm/init.py:86`

<a id="sample_disturbance"></a>

### `sample_disturbance`

```python
def sample_disturbance(rng: np.random.Generator) -> NumpyArray
```

生成四路均值 0、标准差 π 的 Dryden 激励，匹配 gtm_ad.create_disturbance。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>rng</code> | <code>np.random.Generator</code> | <code>—</code> | 调用方持有的随机数发生器，不修改全局随机状态。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 形状 (4,)；不额外按 dt 缩放，外部每次更新后在整个积分步内保持。 |

实现位置：`models/fr_gtm/src/fr_gtm/init.py:62`

<a id="sample_sensor_noise"></a>

### `sample_sensor_noise`

```python
def sample_sensor_noise(rng: np.random.Generator) -> NumpyArray
```

生成 17 路标准正态传感器噪声，通道标准差由 Sensor 内部施加。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>rng</code> | <code>np.random.Generator</code> | <code>—</code> | 调用方持有的随机数发生器。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>NumpyArray</code> | 形状 (17,)；与 gtm_ad.create_sensor_noise 分布一致，去掉旧命令通道。 |

实现位置：`models/fr_gtm/src/fr_gtm/init.py:74`

<a id="read_observation"></a>

### `read_observation`

```python
def read_observation(model: RuntimeInstance[T], packed_y: T | NumpyArray, *, measured: bool = False, output_angles: OutputAngles = 'deg', paths: GTMPaths = ROOT_PATHS) -> Observation
```

解析打包输出为带单位的物理观测；默认 clean_y，可选择带误差的 y。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>model</code> | <code>RuntimeInstance[T]</code> | <code>—</code> | 输出所属的编译模型。 |
| <code>packed_y</code> | <code>T \| NumpyArray</code> | <code>—</code> | continuous_fn/discrete_fn 返回的完整 y 向量。 |
| <code>measured</code> | <code>bool</code> | <code>False</code> | True 读取 y，False 读取 clean_y。 |
| <code>output_angles</code> | <code>OutputAngles</code> | <code>'deg'</code> | 传入观测的角度表示，与构建时的 cfg.output_angles 一致。 |
| <code>paths</code> | <code>GTMPaths</code> | <code>ROOT_PATHS</code> | 模型实例前缀。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>Observation</code> | 主机标量/元组组成的 Observation，不重复解析状态或 effects。 |

实现位置：`models/fr_gtm/src/fr_gtm/init.py:396`

<a id="observation"></a>

### `Observation`

```python
class Observation(gamma_deg: float, alpha_deg: float, beta_deg: float, tas_mps: float, altitude_m: float, euler_deg: tuple[float, float, float], body_rates_deg_s: tuple[float, float, float], nz: float, qbar_pa: float, surfaces_deg: tuple[float, float, float], throttle_percent: float)
```

17 个物理观测的主机数值表示，所有角度/角速率使用 deg、deg/s。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>gamma_deg</code> | <code>float</code> | 正爬升航迹角。 |
| <code>alpha_deg</code> | <code>float</code> | 迎角。 |
| <code>beta_deg</code> | <code>float</code> | 侧滑角。 |
| <code>tas_mps</code> | <code>float</code> | 真空速，m/s。 |
| <code>altitude_m</code> | <code>float</code> | 正向上高度，m。 |
| <code>euler_deg</code> | <code>tuple[float, float, float]</code> | (phi,theta,psi)。 |
| <code>body_rates_deg_s</code> | <code>tuple[float, float, float]</code> | (p,q,r)。 |
| <code>nz</code> | <code>float</code> | 向上为正的法向过载。 |
| <code>qbar_pa</code> | <code>float</code> | 动压，Pa。 |
| <code>surfaces_deg</code> | <code>tuple[float, float, float]</code> | (elevator,aileron,rudder) 实际位置。 |
| <code>throttle_percent</code> | <code>float</code> | 实际有效油门，%。 |

<a id="observation-gamma_deg"></a>

#### `gamma_deg`

```python
gamma_deg: float
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:383`

<a id="observation-alpha_deg"></a>

#### `alpha_deg`

```python
alpha_deg: float
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:384`

<a id="observation-beta_deg"></a>

#### `beta_deg`

```python
beta_deg: float
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:385`

<a id="observation-tas_mps"></a>

#### `tas_mps`

```python
tas_mps: float
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:386`

<a id="observation-altitude_m"></a>

#### `altitude_m`

```python
altitude_m: float
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:387`

<a id="observation-euler_deg"></a>

#### `euler_deg`

```python
euler_deg: tuple[float, float, float]
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:388`

<a id="observation-body_rates_deg_s"></a>

#### `body_rates_deg_s`

```python
body_rates_deg_s: tuple[float, float, float]
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:389`

<a id="observation-nz"></a>

#### `nz`

```python
nz: float
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:390`

<a id="observation-qbar_pa"></a>

#### `qbar_pa`

```python
qbar_pa: float
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:391`

<a id="observation-surfaces_deg"></a>

#### `surfaces_deg`

```python
surfaces_deg: tuple[float, float, float]
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:392`

<a id="observation-throttle_percent"></a>

#### `throttle_percent`

```python
throttle_percent: float
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:393`

<a id="observation-__init__"></a>

#### `__init__`

```python
def __init__(gamma_deg: float, alpha_deg: float, beta_deg: float, tas_mps: float, altitude_m: float, euler_deg: tuple[float, float, float], body_rates_deg_s: tuple[float, float, float], nz: float, qbar_pa: float, surfaces_deg: tuple[float, float, float], throttle_percent: float) -> None
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py`

实现位置：`models/fr_gtm/src/fr_gtm/init.py:365`

<a id="uncertainty"></a>

### `Uncertainty`

```python
class Uncertainty(TypedDict)
```

相对扰动；省略的组使用编译模型的参数默认值。

**属性**

| 名称 | 类型 | 说明 |
| --- | --- | --- |
| <code>weight</code> | <code>float</code> | 重量相对增量，例如 0.03 表示增加 3%。 |
| <code>inertia</code> | <code>Vector</code> | 六元 [Ixx,Iyy,Izz,Ixz,Iyz,Ixy] 相对增量。 |
| <code>c_static</code> | <code>Vector</code> | 六元 [CX,CY,CZ,Cl,Cm,Cn] 静态系数相对增量。 |
| <code>c_e</code> | <code>Vector</code> | 三元 [CX,CZ,Cm] 升降舵系数相对增量。 |
| <code>c_a</code> | <code>Vector</code> | 六元副翼系数相对增量。 |
| <code>c_r</code> | <code>Vector</code> | 六元方向舵系数相对增量。 |

<a id="uncertainty-weight"></a>

#### `weight`

```python
weight: float
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:47`

<a id="uncertainty-inertia"></a>

#### `inertia`

```python
inertia: Vector
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:48`

<a id="uncertainty-c_static"></a>

#### `c_static`

```python
c_static: Vector
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:49`

<a id="uncertainty-c_e"></a>

#### `c_e`

```python
c_e: Vector
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:50`

<a id="uncertainty-c_a"></a>

#### `c_a`

```python
c_a: Vector
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:51`

<a id="uncertainty-c_r"></a>

#### `c_r`

```python
c_r: Vector
```

实现位置：`models/fr_gtm/src/fr_gtm/init.py:52`

实现位置：`models/fr_gtm/src/fr_gtm/init.py:35`

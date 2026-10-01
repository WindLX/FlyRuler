# fr_gtm.constants

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 状态、控制、扰动、参数、噪声与输出向量的维度常量。

## 公开成员

| 名称                              | 类型 | 定义位置 |
| --------------------------------- | ---- | -------- |
| [`XDIM`](#xdim)                   | 属性 | 本页     |
| [`UDIM`](#udim)                   | 属性 | 本页     |
| [`DDIM`](#ddim)                   | 属性 | 本页     |
| [`PDIM`](#pdim)                   | 属性 | 本页     |
| [`NDIM`](#ndim)                   | 属性 | 本页     |
| [`YDIM`](#ydim)                   | 属性 | 本页     |
| [`FEEDBACK_YDIM`](#feedback_ydim) | 属性 | 本页     |

## 定义

<a id="xdim"></a>

### `XDIM`

```python
XDIM = 25
```

状态向量维数：25=pos(3)+vel_body(3)+att_quat(4)+omega(3)+act_pos(4)+dryden(8)。

实现位置：`models/fr_gtm/src/fr_gtm/constants.py:3`

<a id="udim"></a>

### `UDIM`

```python
UDIM = 4
```

控制向量维数：act_cmd(4)，即 4 个作动器指令。

实现位置：`models/fr_gtm/src/fr_gtm/constants.py:5`

<a id="ddim"></a>

### `DDIM`

```python
DDIM = 4
```

扰动向量维数：dryden_noise(4)，即 4 路 Dryden 白噪声。

实现位置：`models/fr_gtm/src/fr_gtm/constants.py:7`

<a id="pdim"></a>

### `PDIM`

```python
PDIM = 33
```

可调参数向量维数：wind(5) + uncertainty(28)，共 33。

实现位置：`models/fr_gtm/src/fr_gtm/constants.py:9`

<a id="ndim"></a>

### `NDIM`

```python
NDIM = 21
```

噪声向量维数：sensor_noise(21)，即 21 路标准化传感器噪声。

实现位置：`models/fr_gtm/src/fr_gtm/constants.py:11`

<a id="ydim"></a>

### `YDIM`

```python
YDIM = 21
```

输出向量维数：13 个物理量加 act_pos(4) 与 act_cmd(4)，共 21。

实现位置：`models/fr_gtm/src/fr_gtm/constants.py:13`

<a id="feedback_ydim"></a>

### `FEEDBACK_YDIM`

```python
FEEDBACK_YDIM = 17
```

因果反馈前缀长度：到实际作动器位置为止的 17 个物理量，不含指令遥测。

实现位置：`models/fr_gtm/src/fr_gtm/constants.py:15`

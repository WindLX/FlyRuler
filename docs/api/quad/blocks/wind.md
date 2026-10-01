# fr_quad.blocks.wind

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

外部给定大气风的坐标系转换。

## 公开成员

| 名称                            | 类型 | 定义位置 |
| ------------------------------- | ---- | -------- |
| [`ExternalWind`](#externalwind) | 函数 | 本页     |

## 定义

<a id="externalwind"></a>

### `ExternalWind`

```python
def ExternalWind() -> None
```

用 body 到 NED 的 DCM 转置把 NED 风速转换到 FRD。

> [!NOTE]
>
> 输入端口 `wind_ned` 是空气质量点相对 NED 系的速度（m/s），`dcm` 为 body 到 NED 的方向余弦矩阵。输出端口 `wind_body` 为 FRD 机体轴下的风速（m/s）；系统随后用 `vel_body - wind_body` 得到相对气流速度。

实现位置：`models/fr_quad/src/fr_quad/blocks/wind.py:6`

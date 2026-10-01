# fr_gtm.proto_projection

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FlyRuler Proto 生产者使用的单位安全投影助手。

## 公开成员

| 名称 | 类型 | 定义位置 |
| --- | --- | --- |
| [`airdata_angles_to_proto_radians`](#airdata_angles_to_proto_radians) | 函数 | 本页 |

## 定义

<a id="airdata_angles_to_proto_radians"></a>

### `airdata_angles_to_proto_radians`

```python
def airdata_angles_to_proto_radians(*, alpha_deg: float, beta_deg: float) -> tuple[float, float]
```

把 GTM 气动角由度换算为 Proto 规范的弧度。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>alpha_deg</code> | <code>float</code> | <code>—</code> | 迎角，单位 deg，须为有限值且落在 [-180, 180]。 |
| <code>beta_deg</code> | <code>float</code> | <code>—</code> | 侧滑角，单位 deg，须为有限值且落在 [-90, 90]。 |

**返回**

| 类型 | 说明 |
| --- | --- |
| <code>tuple[float, float]</code> | tuple[float, float]: 依次为迎角与侧滑角的弧度值 <code>(alpha_rad, beta_rad)</code>。 |

**异常**

| 类型 | 说明 |
| --- | --- |
| <code>ValueError</code> | <code>alpha_deg</code> 非有限或超出 [-180, 180] deg，或 <code>beta_deg</code> 非有限或超出 [-90, 90] deg。 |

```python
from fr_gtm import airdata_angles_to_proto_radians

alpha_rad, beta_rad = airdata_angles_to_proto_radians(
    alpha_deg=5.0, beta_deg=-2.0
)
```

实现位置：`models/fr_gtm/src/fr_gtm/proto_projection.py:8`

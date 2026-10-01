# fr_gtm.blocks.mass

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

GTM 质量与转动惯量不确定性 Block。

## 公开成员

| 名称            | 类型 | 定义位置 |
| --------------- | ---- | -------- |
| [`Mass`](#mass) | 函数 | 本页     |

## 定义

<a id="mass"></a>

### `Mass`

```python
def Mass(cfg: GTMConfig) -> None
```

对重量与六个惯量分量施加相对不确定性。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>GTMConfig</code> | <code>—</code> | GTM 配置，提供标称重量、<code>[Ixx, Iyy, Izz, Ixz, Iyz, Ixy]</code> 标称惯量与 重力加速度。 |

> [!NOTE]
>
> `inertia_unc` 的顺序为 `[Ixx, Iyy, Izz, Ixz, Iyz, Ixy]`，与 gtm_ad 一致；惯性积按源模型的负号约定进入 FRD 惯量张量。零扰动复现标称参考数据，逆惯量用闭式解计算以避免后端特有的矩阵求逆操作。

实现位置：`models/fr_gtm/src/fr_gtm/blocks/mass.py:8`

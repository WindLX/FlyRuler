# fr_quad.blocks.mass

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

可在运行时调整的质量特性，用于鲁棒性与蒙特卡洛研究。

## 公开成员

| 名称                                | 类型 | 定义位置 |
| ----------------------------------- | ---- | -------- |
| [`MassProperties`](#massproperties) | 函数 | 本页     |

## 定义

<a id="massproperties"></a>

### `MassProperties`

```python
def MassProperties(cfg: QuadRotorConfig) -> None
```

按相对扰动缩放标称质量与惯量，并给出解析逆张量。

六个惯量扰动对应 FRD 对称张量的独立分量；镜像的非对角项共享同一个扰动，从而保持对称性。该块假定配置的不确定度上界足够小，使缩放后的张量仍正定。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>QuadRotorConfig</code> | <code>—</code> | 四旋翼配置，提供标称质量、标称惯量与不确定度上界。 |

> [!NOTE]
>
> 运行时参数：`mass_unc` 为 `(1,)` 无量纲相对质量扰动，`inertia_unc` 为 `(6,)` 相对惯量扰动 `[xx, yy, zz, xy, xz, yz]`，两者都裁剪到 `±relative_limit`（默认 0.5）。
>
> 输出端口：`mass` 为 `(1,)` 不确定质量（kg）；`inertia` 为 `(3, 3)` 不确定对称惯量矩阵（kg*m^2）；`inertia_inv` 为 `(3, 3)` 逆惯量矩阵（1/(kg*m^2)）。

实现位置：`models/fr_quad/src/fr_quad/blocks/mass.py:8`

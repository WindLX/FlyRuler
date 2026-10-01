# fr_f16.blocks.mass

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

FRD 机体系下可运行时调整的 F-16 质量特性。

## 公开成员

| 名称                  | 类型 | 定义位置 |
| --------------------- | ---- | -------- |
| [`F16Mass`](#f16mass) | 函数 | 本页     |

## 定义

<a id="f16mass"></a>

### `F16Mass`

```python
def F16Mass(cfg: F16Config) -> None
```

对质量和对称惯量施加有界相对不确定度。

`inertia_unc` 顺序为 `[xx, yy, zz, xy, xz, yz]`；镜像分量共享同一扰动，因此 FRD 惯量张量保持对称。假定配置上界使张量保持正定。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>cfg</code> | <code>F16Config</code> | <code>—</code> | F-16 配置，提供标称惯量与相对不确定度上界。 |

实现位置：`models/fr_f16/src/fr_f16/blocks/mass.py:8`

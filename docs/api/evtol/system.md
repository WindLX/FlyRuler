# fr_evtol.system

> 本页由 `docs/scripts/gen_api_reference.py` 从源码 docstring 生成，请勿手工编辑；重新生成执行 `just api`。

eVTOL 系统装配入口。

把根输入接入执行机构，并复用 std 刚体六自由度方程导出状态。机体力与力矩暂由调用方以根输入提供，推进与气动力块尚未接入，因此还不能做完整的六自由度闭环仿真。

## 公开成员

| 名称                          | 类型 | 定义位置 |
| ----------------------------- | ---- | -------- |
| [`eVTOLSystem`](#evtolsystem) | 函数 | 本页     |

## 定义

<a id="evtolsystem"></a>

### `eVTOLSystem`

```python
def eVTOLSystem(config: eVTOLConfig = _DEFAULT_CONFIG) -> None
```

装配 eVTOL 骨架系统，导出刚体状态与执行机构实际位置。

**参数**

| 名称 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| <code>config</code> | <code>eVTOLConfig</code> | <code>_DEFAULT_CONFIG</code> | 模型配置，默认取模块级 <code>_DEFAULT_CONFIG</code>，提供机体质量、 惯量、控制限幅与初始条件。 |

> [!NOTE]
>
> 根输入：
>
> - `u`：`(4,)`，顺序为 [thrust_N, ele_rad, ail_rad, rud_rad]，接入 `actuator.command`。
> - `force_body`：`(3,)`，FRD 机体力 `[F_x, F_y, F_z]`，单位 N。
> - `moment_body`：`(3,)`，FRD 机体力矩 `[L, M, N]`，单位 N·m。
>
> `force_body` 与 `moment_body` 直接接入 `eom`。推进与气动力块尚未实现，执行机构的 `position_out` 已导出但还没有映射成刚体载荷，因此当前由调用方显式提供机体力与力矩，才能编译并推进刚体状态。

实现位置：`models/fr_evtol/src/fr_evtol/system.py:19`

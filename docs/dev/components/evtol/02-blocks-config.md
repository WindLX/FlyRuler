# 块方程与配置

包内目前只有一个块包装 `eVTOLActuator`，其余三个模块都是 pydantic 配置。这一章给出块的方程、端口与配置字段的语义，以及改动它们时的连带影响。

## eVTOLActuator

`models/fr_evtol/src/fr_evtol/blocks/actuator.py` 只有 40 行，做一件事：把 `eVTOLControlLimits` 转成 std 的 `SimpleActuatorConfig`。

```python
from fly_ruler_core.api.types import BlockHandle


def eVTOLActuator(limits: eVTOLControlLimits, name: str = "actuator") -> BlockHandle:
    return SimpleActuator(
        name,
        SimpleActuatorConfig(
            adim=4,
            is_trim=False,
            gain=limits.gains,
            rate_limit=limits.rates,
            position_lower=limits.lower,
            position_upper=limits.upper,
            initial_position=[limits.thrust_cmd_limit_bottom, 0.0, 0.0, 0.0],
            expose_params=False,
        ),
    )
```

块方程来自 std：状态 `position` 的导数是 `gain * (command - position)`，再依次施加速率与位置限幅；输出 `position_out` 是当前限幅后的位置。四通道的 `gain` 是 `[1.0, 20.2, 20.2, 20.2]`（单位 1/s），推力通道的跟踪比三个舵面通道慢二十倍。

| 端口 | 维度 | 含义 |
| --- | --- | --- |
| 输入 `command` | 4 | `[thrust_N, ele_rad, ail_rad, rud_rad]` |
| 状态 `position` | 4 | 实际位置，初值 `[thrust_cmd_limit_bottom, 0, 0, 0]` |
| 输出 `position_out` | 4 | 与 `position` 同步，供导出与后续载荷映射 |

`expose_params=False` 是有意的：增益与限幅编译成常量，因此 `model.p` 里只有刚体块的 19 个参数。想在运行期改限幅要把它改成 `True`，同时 `n_p` 会增加 `4 adim` 个参数，用户页的参数表与记录列名都要同步。

模块没有推进、气动力与旋翼控制分配：`eVTOLActuator` 只是限幅包装，`Tmax`、`Tmin`、`CT`、`D`、`RPMMax` 这些常量当前没有任何消费者。

## eVTOLPlantConstants

`models/fr_evtol/src/fr_evtol/config.py` 的机体与推进常量，全部 SI：

| 字段 | 默认值 | 单位 | 说明 |
| --- | --- | --- | --- |
| `mass` | 20.97 | kg | 整机质量 |
| `b` | 2.930 | m | 翼展 |
| `s` | 0.97402 | m² | 参考面积 |
| `c` | 0.341 | m | 平均气动弦长 |
| `inertia` | `[[4.1, 0, -0.1], [0, 6.2, 0], [-0.1, 0, 8.7]]` | kg·m² | 非对角元取 `-Ixz`，与 `fr_f16`、`fr_gtm` 一致 |
| `inertia_inv` | 空列表 | 1/(kg·m²) | 由 `model_post_init` 用 `np.linalg.inv` 填充，显式传入时不覆盖 |
| `Cp` | 2 | — | 模型系数 |
| `alpha0` | `Angle.deg_to_rad(15)` | rad | 迎角常量 |
| `M` | 30 | — | 模型系数 |
| `tau_eng` | 1/6 | s | 发动机一阶滞后时间常数 |
| `D` | 24/24/24/24/20 in 的换算值 | m | 5 个旋翼直径 |
| `Tmax` | 9.466×4 与 11.501 kgf 的换算值 | N | 5 个旋翼最大推力 |
| `Tmin` | `[0.0] * 5` | N | 5 个旋翼最小推力 |
| `CT` | `[0.9] * 5` | — | 5 个旋翼推力系数 |
| `RPMMax` | `None` | rpm | 最大转速；`None` 表示转速→推力路径暂不可用 |

`Tmax`／`Tmin` 直接以 N 给出，足以定义推力上下限；`CT`、`D` 与 `RPMMax` 属于尚未接入的转速换算路径，所以默认值允许 `RPMMax` 缺省。

## eVTOLControlLimits

四通道顺序固定为 `[thrust_N, ele_rad, ail_rad, rud_rad]`，`lower`、`upper`、`rates`、`gains` 都是按这个顺序展开的只读属性。

| 通道   | 下限              | 上限                    | 速率上限      | 增益 |
| ------ | ----------------- | ----------------------- | ------------- | ---- |
| 推力   | `sum(Tmin)` = 0 N | `sum(Tmax)` ≈ 483.777 N | ≈ 967.554 N/s | 1.0  |
| 升降舵 | -25°              | 25°                     | 60°/s         | 20.2 |
| 副翼   | -21.5°            | 21.5°                   | 80°/s         | 20.2 |
| 方向舵 | -30°              | 30°                     | 120°/s        | 20.2 |

另有迎角 `[-20°, 45°]` 与侧滑角 `±30°` 两组限幅字段，当前没有块消费。推力上限按整机 5 台旋翼标定（推重比约 2.35），速率上限取 2 倍满推每秒；三个舵面通道的角度限幅与增益沿用 F16 示例初值，本机还没有气动舵面数据。

## eVTOLInitialCondition 与 eVTOLConfig

| 字段         | 默认值                            | 说明     |
| ------------ | --------------------------------- | -------- |
| `pos_ned`    | `[0, 0, 0]`                       | 地面     |
| `vel_body`   | `[0, 0, 0]`                       | 静止     |
| `euler`      | `[0, 0, 0]`                       | 水平     |
| `omega_body` | `[0, 0, 0]`                       | 无转动   |
| `control`    | `[mass * 9.8, 0, 0, 0]` ≈ 205.5 N | 悬停推力 |

`quat` 是由 `euler` 按 ZYX 顺序换算的 scalar-first 四元数属性，不是可设置字段；换初值要改 `euler`。`eVTOLConfig` 只是把 `constants`、`limits`、`initial` 三个字段聚在一起，`default()` 返回全默认实例，没有 TOML 装载入口。

## 连带影响

- 改旋翼数量要同时改 `D`、`Tmax`、`Tmin`、`CT` 四个列表长度，并重算 `eVTOLControlLimits.thrust_cmd_limit_top`／`thrust_rate_limit`；后者当前把 `4 × 9.466 + 11.501` 写死在类字段里，不随 `Tmax` 自动推导。
- `tests/test_config.py` 断言 `thrust_cmd_limit_top == sum(Tmax)`、`thrust_cmd_limit_bottom == sum(Tmin)`、`thrust_rate_limit == 2 * sum(Tmax)`，改动限幅必须让这三条继续成立。
- 改 `eVTOLInitialCondition.control` 的推力分量时注意与 `mass` 的耦合：悬停推力按 `mass * 9.8` 给出，测试里 `pytest.approx` 校验这一关系。
- 把执行机构改成 `expose_params=True` 会让 `n_p` 从 19 变为 35，`Root.actuator::gain` 等参数会出现在记录列名里。
- 惯量改成非对称或非正定目前没有校验：`eVTOLPlantConstants` 只保证求逆不报错，如果后续要加载真实机型数据，需要补 `model_post_init` 校验。

## 怎么验证

```bash
cd models/fr_evtol
just test-one tests/test_config.py
```

配置侧四个用例覆盖惯量与惯量逆互逆、`RPMMax` 可设置、推力限幅与整机推力标定一致、初值为地面静止加悬停推力。块包装没有独立测试，行为由 `tests/test_system.py` 的推进用例间接覆盖，见[验证与扩展](/dev/components/evtol/03-verification)。

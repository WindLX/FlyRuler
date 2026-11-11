# 初值、输入与参数

编译完成后要喂三类数据：17 元状态、三组根输入与 19 个运行时参数。这一章给出每条路径的维度、单位与来源，以及怎么按路径读写。

## 状态

`model.x` 有 5 条路径、共 17 个数值：

| 路径 | 维度 | 单位 | 含义 |
| --- | --- | --- | --- |
| `Root.eom::pos_ned` | 3 | m | NED 位置 |
| `Root.eom::vel_body` | 3 | m/s | 机体系速度 |
| `Root.eom::quat` | 4 | 无量纲 | 姿态四元数，scalar-first，机体系相对 NED |
| `Root.eom::omega_body` | 3 | rad/s | 机体系角速度 |
| `Root.actuator::position` | 4 | — | 执行机构位置，顺序 `[thrust_N, ele_rad, ail_rad, rud_rad]` |

按路径构造，未出现的条目保留注册初值（执行机构从零位开始）：

```python
state = model.x.build(
    {
        "Root.eom::pos_ned": np.array([0.0, 0.0, 0.0]),
        "Root.eom::vel_body": np.array([0.0, 0.0, 0.0]),
        "Root.eom::quat": np.asarray(cfg.initial.quat),
        "Root.eom::omega_body": np.array([0.0, 0.0, 0.0]),
    }
)
```

`config.initial` 的默认值是地面静止、单位姿态，控制量取悬停推力 `mass * 9.8`。`eVTOLInitialCondition.quat` 由 `euler` 按 ZYX 顺序换算成 scalar-first 四元数；四元数给错时刚体积分会破坏单位长度，测试里用 `atol=1e-12` 卡住这一点。

`model.x.default()` 不适用：五条状态路径全部 `has_default=False`。

## 输入

`model.u.keys` 有 3 条路径、共 10 个数值，顺序按声明排列：

| 路径 | 维度 | 单位 | 含义 |
| --- | --- | --- | --- |
| `Root::u` | 4 | — | 指令，`[thrust_N, ele_rad, ail_rad, rud_rad]`，接到 `actuator.command` |
| `Root::force_body` | 3 | N | 机体系合力，直接接到 `eom.force_body` |
| `Root::moment_body` | 3 | N·m | 机体系合力矩，直接接到 `eom.moment_body` |

```python
inputs = model.u.build(
    {
        "Root::u": np.asarray(cfg.initial.control),
        "Root::force_body": np.array([0.0, 0.0, -cfg.constants.mass * 9.8]),
        "Root::moment_body": np.zeros(3),
    }
)
```

`Root::u` 与 `force_body` 是两套独立输入：前者只经过执行机构，不产生任何力。想让飞机动起来必须自己写 `force_body` 与 `moment_body`，见[推进与记录](/guide/components/evtol/03-simulate)。

## 参数

`model.p` 有 3 条路径、共 19 个数值：

| 路径 | 维度 | 单位 | 默认值 |
| --- | --- | --- | --- |
| `Root.eom::mass` | 1 | kg | `20.97` |
| `Root.eom::inertia` | 3×3 | kg·m² | `[[4.1, 0, -0.1], [0, 6.2, 0], [-0.1, 0, 8.7]]` |
| `Root.eom::inertia_inv` | 3×3 | 1/(kg·m²) | 由 `inertia` 在构造配置时求逆 |

参数直接是质量与惯量本身，不是相对不确定度；改 `model.p` 只影响这一次运行，不会回写 `config`。按路径读改：

```python
params = model.p.read(model.p.default(), by="path")
params["Root.eom::mass"] = np.array([cfg.constants.mass])
params["Root.eom::inertia"] = np.asarray(cfg.constants.inertia)
params["Root.eom::inertia_inv"] = np.asarray(cfg.constants.inertia_inv)
params = model.p.build(params)
```

`inertia_inv` 要跟 `inertia` 保持互逆，测试用 `inertia @ inertia_inv ≈ I`（`atol=1e-12`）校验；只改 `inertia` 而不改 `inertia_inv` 会得到不一致的动力学。

## 边界与常见坑

| 情况 | 说明 |
| --- | --- |
| 状态顺序 | 用 `model.x.build({路径: 值})` 按路径组装，不要依赖 `keys` 顺序手工拼数组 |
| 四元数顺序 | scalar-first `[w, x, y, z]`，不是 `[x, y, z, w]` |
| 初值里的推力 | 悬停推力写在 `control` 里，它只决定执行机构起点，不产生升力 |
| 参数数量 | 只有质量、惯量与惯量逆 19 个；没有气动系数、旋翼或风参数可调 |
| `u` 的键名 | 是 `Root::u`；状态与参数用双冒号分层路径 `Root.eom::...`，不要混用 |

## 这一章用到的 API

- [`eVTOLConfig`、`eVTOLPlantConstants`、`eVTOLInitialCondition`](/api/evtol/config)：初值与常量
- [`RuntimeInstance.x`、`.u`、`.p`](/api/core/runtime/index)：状态、输入与参数的路径化读写

## 相关页面

- [组装与编译](/guide/components/evtol/01-build)：先拿到 `model`
- [推进与记录](/guide/components/evtol/03-simulate)：把输入喂进推进循环
- [能力边界与扩展](/guide/components/evtol/04-boundaries)：参数面的现状

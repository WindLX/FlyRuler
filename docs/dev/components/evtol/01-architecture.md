# 装配与语义边界

`models/fr_evtol/src/fr_evtol/system.py` 只有 93 行，装配关系可以一眼读完：三个根输入、两个块、八条导出。这一章给出接线表、状态布局与不变量，以及改装配时要注意的连带影响。

## 接线

| 来源 | 目标 | 说明 |
| --- | --- | --- |
| `fr.input("u", (4,))` | `actuator.command` | 顺序 `[thrust_N, ele_rad, ail_rad, rud_rad]`，经一阶执行机构限幅 |
| `fr.input("force_body", (3,), unit="N")` | `eom.force_body` | FRD 机体系合力 `[F_x, F_y, F_z]` |
| `fr.input("moment_body", (3,), unit="N*m")` | `eom.moment_body` | FRD 机体系合力矩 `[L, M, N]` |
| `actuator.position_out` | `fr.export` | 只导出，尚未映射成刚体载荷 |
| `eom.pos_ned_out`、`vel_body_out`、`velocity_ned`、`quat_out`、`omega_body_out`、`euler_angles` | `fr.export` | 刚体状态与派生量 |

`eom` 用 `RigidBody6DOFQuaternion("eom", RigidBody6DOFConfig(enable_geodetic_output=False, mass=..., inertia=..., inertia_inv=...))` 构造。质量与惯量以配置值传入，因此在运行期表现为可改参数而不是根输入。

`control_actual_deg` 由 `fr.math.vector([...])` 拼出：`position_out[0]` 是推力（N）直接透传，索引 1、2、3 用 `fr.math.degrees` 转成角度。名字里的 `deg` 只对后三个分量成立。

## 状态布局

编译后 `n_x=17`、`n_xd=0`，状态来自两个块：

| 来源 | 状态 | 数量 |
| --- | --- | --- |
| `eom` | `pos_ned (3,)`、`vel_body (3,)`、`quat (4,)`、`omega_body (3,)` | 13 |
| `actuator` | `position (4,)` | 4 |

按路径给出初值时用 `model.x.build({...})`，未出现的条目取注册初值（执行机构为 `thrust_cmd_limit_bottom=0` 与三个零角度）。五条路径全部 `has_default=False`，`model.x.default()` 不可用。

运行期参数 `n_p=19` 来自刚体块：`Root.eom::mass`（1）、`Root.eom::inertia`（9）、`Root.eom::inertia_inv`（9）。它们是直接的质量与惯量，改参数不回写 `config`。

## 不变量

- 状态总数固定为 `13 + 4 = 17`，且没有离散状态（`n_xd=0`）。
- 根输入共 10 个数值、3 条路径；`model.u.keys` 按声明顺序返回 `["Root::force_body", "Root::moment_body", "Root::u"]`。
- 姿态状态是 SO3 流形上的 scalar-first 四元数，`quat` 的描述是 `SO3 attitude (body relative to NED)`。
- 所有力与力矩都在 FRD 机体系；NED 只在导出量中出现。海拔约定沿用其它模型：`altitude = -pos_ned[2]`。
- 刚体块不含重力，系统也没有重力块；`Root::force_body` 为零时状态不变。
- `inertia` 与 `inertia_inv` 必须互逆，配置层用 `model_post_init` 保证默认值自洽。
- 执行机构的位置初值是 `[thrust_cmd_limit_bottom, 0, 0, 0]`，因此悬停推力要靠指令逐步跟随。
- `eVTOLSystem` 返回 `None` 并被 `@fr.system` 装饰，调用方用 `eVTOLSystem.build("Root", cfg)` 拿到 `PyIrBuilder`。

## 语义边界

| 边界 | 现状 |
| --- | --- |
| 载荷来源 | 全部由调用方在运行期提供，包内没有任何力生成块 |
| 推力语义 | `Root::u[0]` 只是执行机构指令，与旋翼推力之间没有映射 |
| 旋翼数量 | 配置里是 5 个旋翼的参数面，但 `SimpleActuator` 只有 4 个控制通道 |
| 大气与地面 | 未接入：没有高度、动压、地面接触或风的块 |
| 配平与线性化 | 不可用：动力学右侧不自洽，没有可配平的力平衡 |
| 手柄与 Proto | 只提供 `examples/fly_stick_profiles/` 配置，联调依赖由 `just setup-stick` 单独引入 |

## 连带影响

- 把 `actuator.position_out` 接到 `eom.force_body`／`eom.moment_body` 时，需要先去掉对应的根输入，否则同一输入端口会有两个来源；随后 `model.u.keys`、`n_u` 与 `tests/test_system.py` 的断言都要同步。
- 新增力或力矩来源时，先求和再接入刚体块，保持每个输入端口只有一个来源，否则编译报 `unconnected_block_input` 或来源冲突。
- 改动状态布局（例如给刚体开 `enable_geodetic_output`）会改变 `model.y.keys` 与记录列名，需要同步用户页的输出分组表。
- 修改配置里的质量或惯量会同时改变默认参数与 `initial.control[0]` 的悬停推力，两者都要检查。

## 怎么验证

```bash
cd models/fr_evtol
just test
```

`tests/test_system.py` 覆盖装配与推进两条线：`model.u.keys` 顺序、`n_x == 17`、五步推进后状态有限且四元数范数为 1、`control_actual[0]` 落在零位与指令之间。细节见[验证与扩展](/dev/components/evtol/03-verification)。

# evtol 实现：当前结构与后续入口

`fr_evtol` 是 eVTOL 模型包，当前由配置层、一个执行机构块包装与一个系统装配组成。包内三层分工固定：配置层用 pydantic 描述机体常量、控制限幅与初值，块层包装 std 的执行机构，系统层把根输入、执行机构与 std 刚体块接起来。推进与气动力块还没有落地，执行机构的输出还没有映射成刚体载荷，`eVTOLSystem` 需要调用方提供机体力与力矩才能推进状态。

坐标系与其它模型一致：NED/FRD，机体 z 轴向下，姿态为 scalar-first 四元数 `[w, x, y, z]`；质量、位置、速度、力与力矩等公开量统一采用 SI 单位。刚体方程直接复用 std 的 `RigidBody6DOFQuaternion`，包内不复制 EOM 公式。

## 架构原理

```mermaid
flowchart LR
  U["Root::u (4)<br/>thrust_N, ele_rad, ail_rad, rud_rad"] -->|command| A["actuator<br/>eVTOLActuator"]
  A -->|position_out| Y["Root::control_actual"]
  F["Root::force_body / moment_body<br/>由调用方提供"] --> E["eom<br/>RigidBody6DOFQuaternion"]
  E --> S["刚体状态导出<br/>pos_ned, vel_body, quat, omega_body, euler"]
  A -.->|"载荷映射待接入"| E
```

各分层的职责与实现位置：

| 分层 | 实现位置 | 职责 |
| --- | --- | --- |
| 配置 | `models/fr_evtol/src/fr_evtol/config.py` | `eVTOLConfig` 聚合 `eVTOLPlantConstants`、`eVTOLControlLimits` 与 `eVTOLInitialCondition`；机体常量按 5 个旋翼参数化 |
| 块 | `models/fr_evtol/src/fr_evtol/blocks/` | 目前只导出 `eVTOLActuator`，它按四通道限幅构造 std 的 `SimpleActuator` |
| 系统 | `models/fr_evtol/src/fr_evtol/system.py` | `eVTOLSystem` 创建 `actuator` 与 `eom`，把 `u` 接到执行机构，导出状态与实际控制量 |

配置层的关键约定：

- `eVTOLPlantConstants.inertia_inv` 默认为空列表，`model_post_init` 用 `np.linalg.inv` 从 `inertia` 求逆填充，两个字段始终自洽。
- `eVTOLControlLimits` 的四通道顺序固定为 `thrust_N`、`ele_rad`、`ail_rad`、`rud_rad`；`lower`、`upper`、`rates`、`gains` 都是从这个顺序展开的属性。
- `eVTOLInitialCondition.quat` 由 ZYX 欧拉角换算成 scalar-first 四元数，输入仍是欧拉角。
- 旋翼参数以 5 元素列表给出：`D`、`Tmax`、`Tmin`、`CT`；`RPMMax` 默认为 `None`，等待推进数据。

系统层现在的装配：`u` → `actuator.command`，`force_body`、`moment_body` → `eom`，执行机构输出 `position_out` 只导出、还没有变成刚体载荷。默认配置的编译结果是 `n_x=17`、`n_u=10`、`n_p=19`、`n_y=27`。

> [!NOTE]
>
> 刚体块 `RigidBody6DOFQuaternion` 只接受机体力与力矩输入，本身不含重力项，本系统也没有接入重力块。要让状态真的动起来，调用方必须写 `Root::force_body` 与 `Root::moment_body`；留空则两个根输入为零，调用方只提供姿态与推力指令时看不到飞行响应。

## 公开接口

| 分组 | 代表名字 | 说明 |
| --- | --- | --- |
| 配置 | `eVTOLConfig`、`eVTOLConfig.default()` | 顶层配置聚合；`default()` 返回全部字段取默认值的实例 |
| 配置 | `eVTOLPlantConstants` | 质量 20.97 kg、机翼几何、惯量与 5 旋翼推进常量；`RPMMax` 默认 `None` |
| 配置 | `eVTOLControlLimits` | 四通道 `lower`、`upper`、`rates`、`gains`；推力限幅按本机标定（上限 `sum(Tmax)=483.777 N`），`gains` 仍是示例值 |
| 配置 | `eVTOLInitialCondition` | 位置、机体系速度、欧拉角、角速度与初始控制量；`quat` 为 scalar-first，默认取地面静止加悬停推力 |
| 块 | `eVTOLActuator` | `def eVTOLActuator(limits: eVTOLControlLimits, name: str = "actuator")`，输入端口 `command`，状态 `position`，输出 `position_out` |
| 系统 | `eVTOLSystem` | `def eVTOLSystem(config: eVTOLConfig = _DEFAULT_CONFIG) -> None`，创建 `actuator` 与 `eom`，接好根输入并导出状态 |

完整签名、字段与默认值见 [API 参考](../../api/evtol/index.md)，其中配置逐字段说明在 [config](../../api/evtol/config.md)，系统装配在 [system](../../api/evtol/system.md)，执行机构在 [blocks/actuator](../../api/evtol/blocks/actuator.md)。

## 扩展点

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| 把执行机构输出映射成刚体载荷：`models/fr_evtol/src/fr_evtol/system.py` 中 `actuator.position_out` 到 `eom.force_body`、`eom.moment_body` 的连接 | 去掉两个力/力矩根输入后仍能编译，并补一条数值回归 |
| 接入推进与气动力块：`models/fr_evtol/src/fr_evtol/system.py` 的装配与 `models/fr_evtol/src/fr_evtol/blocks/` 的新块 | 编译成功，且刚体输入端口有来自块的连接 |
| 新增推进或气动力块：`models/fr_evtol/src/fr_evtol/blocks/` 与同目录 `__init__.py` 的 `__all__` | `just check-lint`、`just check-types`，再跑 `just test` |
| 修改旋翼数量或推进常量：`models/fr_evtol/src/fr_evtol/config.py` 的 `eVTOLPlantConstants` | `just test-one tests/test_config.py` 中惯量自洽与限幅长度断言 |
| 调整控制限幅与增益：`models/fr_evtol/src/fr_evtol/config.py` 的 `eVTOLControlLimits` | `just test-one tests/test_config.py`，并确认执行机构初始位置取到 `thrust_cmd_limit_bottom` |
| 增加示例流程：`models/fr_evtol/examples/` 与 `models/fr_evtol/justfile` 的新 recipe | 新 recipe 从 `eVTOLConfig.default()` 走到编译，并同步更新用户页 |

## 验证

命令都在 `models/fr_evtol/` 目录下通过该目录的 `justfile` 执行，仓库根 `just setup` 之后即可使用。

| 命令 | 覆盖范围 |
| --- | --- |
| `just test` | `tests/` 下全部 pytest 用例：`tests/test_config.py` 四个用例（惯量与限幅自洽、`RPMMax` 可设置、推力限幅按本机标定、初值为地面悬停）与 `tests/test_system.py` 两个用例（系统可编译且每个块输入都有来源、带载荷推进一步后状态有限） |
| `just test-one tests/test_config.py` | 单个测试文件或单个用例，用于改动配置字段后的窄验证 |
| `just check-lint` | 对 `src/`、`tests/`、`examples/` 执行 ruff check 与格式检查 |
| `just check-types` | 对 `src/`、`tests/` 执行 mypy |
| `just check` | `check-lint` 与 `check-types` 的组合，是提交前的窄门 |
| `just build` | 用 uv 构建 `fr_evtol` 分发包 |
| `just pre-commit` | 依次执行 `check`、`test`、`build` |
| `just setup-stick` | 引入 fly-stick 与 proto 绑定，用于手柄联调；可选，不是测试前置 |

当前测试覆盖配置默认值与系统装配两条线；`eVTOLActuator` 没有独立测试，它的行为通过系统用例间接验证。推进与气动力块尚未实现，因此还没有端到端的飞行数值回归。

## 相关页面

- [evtol：eVTOL 模型](../../guide/components/evtol.md)：用途、安装与使用范式
- [API 参考](../../api/evtol/index.md)：`fr_evtol` 的签名与默认值
- [std 实现](std.md)：`SimpleActuator` 与 `RigidBody6DOFQuaternion` 的接口
- [开发总览](../index.md)：各包的开发入口

---
id: IM-217
kind: work
group: std
title: 拆分StateSpace与LPVStateSpace并配置固定矩阵稀疏存储
status: done
completion_note: 完成四个 cfg-only 连续/离散状态空间 Block、x_out 与外部状态反馈调度，清理旧公开 helper/回调并同步测试、示例和正式文档。续修 GroundContact 的旧参数存储断言，完整 std 测试全部通过。
completion_evidence: 状态空间实现与91项回归见 packages/fly_ruler/python/fly_ruler_std/blocks/{continous,discrete}/{state_space,lpv_state_space}.py 和 tests/std/blocks/test_{state_space,discrete_state_space,state_space_outputs}.py；完整 std：JAX_PLATFORMS=cpu JAX_ENABLE_X64=true uv run --no-sync pytest packages/fly_ruler/tests/std -o addopts= -q，338 passed、1项CasADi FutureWarning，耗时131.64s；GroundContact窄测10项通过，ruff检查/格式检查通过；此前教学示例57通过/3跳过、四组根静态门禁和文档运行验证通过，27个文档示例全部通过。
---

## 目标

按用户最终确认实现连续与离散四个状态空间 Block：continous/discrete 下各有 StateSpace 与 LPVStateSpace，全部只接收 cfg，并输出 y 和 x_out。普通 SS 保留原参数 A/B/C/D、默认值、路径、初值与任意更新契约；固定矩阵及 sparse 在配置中。LPV 配置包含 grids 与 NumPy A/B/C/D 节点数组及策略，标准 Block 仅从 rho 输入接受外部调度。

删除上一版 data/scheduling/bind 及统一数据包装接口，不提供公开 lpv_state_space(x,u,rho,cfg) 函数。用户自行实现调度表达式或调度 Block；可以把直接状态输出 x_out 经外部调度 Block 回接 rho，实现 rho(x_out)。ZOH/c2d 在外部显式处理，离散版直接消费已离散矩阵，不自动求指数或另建准备缓存。

本单修改上游 std、相关测试/示例/正式文档和本记录。用户已授权提交本项修改；不创建分支、不推送发布、不包含其他会话的 core/native 改动或受限 FLEXOP 资产。

## 验收

1. 连续 StateSpace(cfg) 的原 dense 参数用法继续可用，A/B/C/D 默认值、状态路径和更新方式不变，不根据参数默认零值改变结构。配置一起提供固定四矩阵时推导维数，冲突/缺项/非法形状/非有限值明确拒绝；sparse=True 仅适用于固定矩阵。
2. 连续与离散 LPVStateSpace 的签名均只有 cfg；grids、A/B/C/D 静态数组和方法/边界/sparse/元数据全部在 LPVStateSpaceConfig。float64 数组不转换为列表或额外复制，持久化使用最终 IR/资源的 Compiler.save/load，不伪造含数组配置的 JSON/TOML 往返。
3. 标准 LPV 始终有 u/rho 输入，rho 分量顺序与网格一致。无 scheduling 回调、bind 协议、公开内部调度 helper；x_out 直接输出状态，允许用户在独立 Block 里计算 rho(x_out) 再回接，并验证状态反馈不被误判为代数直馈环。
4. 四个 Block 均输出 x_out:(n,)，单位沿用状态单位。连续版 discrete_fn 的 x_out 对应积分后连续状态；离散版 y/x_out 均读提交前旧离散状态，提交结果在 xd_next，continuous_fn 不提交。
5. 离散 StateSpace/LPVStateSpace 放在 blocks/discrete，复用配置和私有矩阵声明，使用 dstate 与 sample_at="start" 的 next_step。直接执行 Ad*x+Bd*u；不乘 dt、不自动 c2d，一次 discrete_fn 只提交一次。混合模型端点输出可能用端点 rho/u，但状态仍为旧 dstate，文档明确说明。
6. sparse 只删除固定严格零项或 LPV 全节点严格零项；复用 matrix/matrix_table/@、AD、资源及 native 链路，不在 std 另写矩阵核、插值核或 C 补丁。
7. 公开导出、精确 Config 类型、docstring、单位、相关全部 user/dev/API 和 examples/catalog 与真实源码一致；删除旧回调/数据包装/自动 ZOH 承诺，新增离散教学源并登记执行测试，已有 snippet region 保留。
8. 验证 NumPy/CasADi/JAX/native 的值、外部调度 AD、高阶导数、多轴 linear/cubic、边界、非零 D/非方阵 C、配置拒绝、旧参数、连续轨迹/离散递推、x_out 单位与时序、混合步初采样、状态反馈、native batch、归档恢复及第二次真实构建缓存。相关 Compiler 使用 cache_policy="reuse"。
9. 完成最窄回归、std 类型、全部教学示例、正式文档及适用根分组门禁；在实际所属仓只提交本项修改。根仓文档/examples 全面检索并核对当前接口，独立 fr_flexop 的生产接入/受限回放仍归下游，不直接改该子仓。

## 推荐interface

- continous.StateSpace("plant", StateSpaceConfig(xdim=..., udim=..., ydim=...))：原 dense 参数用法。
- continous.StateSpace("plant", StateSpaceConfig(A=..., B=..., C=..., D=..., sparse=True))：固定连续 SS。
- continous.LPVStateSpace("lpv", LPVStateSpaceConfig(grids=(...), A=..., B=..., C=..., D=..., sparse=True))：连续外部调度 LPV；control >> lpv.u，rho_expression >> lpv.rho。
- discrete.StateSpace / discrete.LPVStateSpace：相同 cfg-only 调用，A/B 为已离散 Ad/Bd；状态在 model.xd。
- 四者均可访问 block.x_out；用户可自行声明调度 Block，把 x_out 接入再将其 rho 输出回接。标准库不提供公开的 lpv_state_space 表达式函数。

## 数学与时序

连续：dx=A(rho)*x+B(rho)*u，y=C(rho)*x+D(rho)*u，x_out=x。普通 SS 的矩阵不依赖 rho。离散：xd_next=Ad(rho_start)*xd+Bd(rho_start)*u_start，使用步初更新候选并在主步结束提交。

离散返回 y/x_out 读旧 xd；若外部 rho/u 依赖其他连续状态，主步端点输出用端点查询/输入与旧 xd。连续 x_out 则对应当前连续状态，discrete_fn 中是推进后的状态。外部状态反馈 rho(x_out) 的状态依赖由 core 路由和调度识别，AD 保留状态到查询的链路。

ZOH 由调用者在外部使用既有 c2d 准备；采样周期须与运行方一致。节点先离散再插值一般不等于查询点求指数，Block 不隐式改变这种近似。

## 与现有工单及写区的关系

- [[IM-214]]/[[IM-216]]：直接消费当前 matrix/matrix_table 和静态非零结构，不恢复旧稀疏入口，不为参数增加虚假的 sparse 标记。
- [[IM-211]]：插值与消费预排由 core lowering 负责，本单不复制。
- [[IM-215]]：消费现有 native 资源部署能力，不修改共享 Compiler、ResourceCatalog、native 绑定或模板。原自动 ZOH 准备所需的共享写区协调已取消，不再等待聊天消息授权。
- fr_flexop：下游在其本地工单接入公开 SS/LPV；受限资产和生产回放不进入上游 CI，不由本轮修改该子仓。

## 实现入口与验证

实现：packages/fly_ruler/python/fly_ruler_std/blocks/{continous,discrete}/{state_space,lpv_state_space}.py 与两个 __init__.py。连续/离散复用私有矩阵声明，不提供用户调用的内部调度函数。

回归：tests/std/blocks/test_state_space.py、test_discrete_state_space.py、test_state_space_outputs.py、test_signal_blocks.py、test_config_definitions.py 及 typing/block_configs.py。教学源 examples/std/continuous.py 与 discrete_state_space.py 分别展示连续资源/外部状态反馈及外部 c2d/离散递推，examples/catalog.toml、examples/README.md 和独立进程测试同步。

文档：docs/guide/components/std*、docs/dev/components/std*、生成的 api/std/blocks/{continous,discrete}/index.md 以及所有引用入口。根门禁使用 check-packages/check-models/check-toolkit/check-docs，教学源使用 test-examples，文档运行验证使用 _test-docs-runtime。

## 当前下一步

状态空间、GroundContact 参数断言与剩余 CasADi 测试警告均已修复。测试数值边界显式转 NumPy，19项相关测试在 FutureWarning 转错误模式下通过；本项无需后续代码修改。

## 进展

- 2026-10-16：连续独立切片已落盘：StateSpaceData、维数推导/冲突拒绝、sparse资源、外部rho与单次绑定内部调度、配置元数据及旧参数入口；补齐continuous教学源与相关user/dev/API。NumPy/CasADi/JAX值和JAX/CasADi Hessian、dense native/保存恢复已有实际结果。sparse native在IM-215当前并行写区失败：resources.cmake引用不存在的native_resources_config.cmake，配置日志对应当时的 test_internal_schedule_ad_and_archive 回归；不覆盖对方模板。ZOH Compiler延迟准备需要写区协调，等待用户的消息授权；全单未完成。
连续数据回归17通过（NumPy/CasADi/JAX、内外调度、边界、维数、Hessian与保存恢复）；旧signal_blocks回归19通过；just test-examples为55通过/3显式环境跳过；just _check-python-std通过。文档check通过、API漂移通过，最后新增rho_unit后再跑文档check。sparse native失败保留，无ZOH和大表性能/下游FLEXOP验收，不宣称全单完成。
- 2026-10-16：最后文档just check退出0，API漂移通过；所有相关旧SS教学源continuous/blocks/workflow已改cache_policy=reuse，blocks/workflow实际脚本复验通过。当前交付只含连续LTI/LPV切片，ZOH缓存准备和native共享区域等待协调授权；本轮未跑四模型、全包/core、toolkit和大表性能门禁。
- 2026-10-16：用户最新纠正：撤销统一StateSpace兼容LTI/LPV与自动ZOH的设计，改为普通SS和LPV两个独立Block；ZOH由用户在外部处理。本轮先重新设计并解释现有param与静态matrix的稀疏语义，不继续原ZOH/Compiler准备实现。已核对当前源码：fr.param无sparse参数，矩阵稀疏视图来源仅为静态矩阵资源；符号matrix路径不会凭参数默认值形成稀疏结构。原目标/验收中统一入口、自动ZOH和相应缓存准备要求被最新用户要求取代，详细新接口待本轮设计讨论收敛。
- 2026-10-16：fr_flexop会话按用户再次确认同步ZOH边界：数值离散与文件管理由下游负责；IM-28已实现缺表自动c2d/保存及启动复用，500us原矩阵指数/96端点/重启响应回归已通过。已将本单原自动ZOH与Compiler延迟准备验收替换为消费已离散矩阵；保留上游独立SS/LPV设计讨论及既有进展。
- 2026-10-16：按最新确认方案完成独立StateSpace/LPVStateSpace；固定SS矩阵与sparse在配置，旧参数模式保持，LPV使用普通表数组与单次Signal建模回调；删除上一版StateSpaceData、StateSpaceSchedule、StateSpaceScheduling和bind。新50项回归已完成：首轮43通过，7项测试误写DiscreteResult.x已改x_next并定点7通过；其中12项矩阵值回归新增NumPy/CasADi/JAX归档后复测通过。native dense/sparse及batch真实构建/恢复通过，旧缺失native_resources_config.cmake问题在当前IM-215链路已不再出现。本轮根check-packages/check-models/check-toolkit/check-docs全部退出0；示例55通过/3显式环境跳过。std其余245项首轮244通过，1项既有rotation JAX有限差分因独立运行缺x64环境失败，按core测试的x64环境定点复验中；不修改无关rotation代码。正式文档已替换旧设计，API及catalog覆盖同步。
- 2026-10-16：最终结果：SS/LPV专属50项回归、其余std245项合并证据通过，旧rotation的32位有限差分失败以标准JAX x64环境定点3项通过解除；不改rotation代码。四组根静态门禁、最终check-docs/API漂移通过；文档26单测、23页图示、26个真实教学源通过。旧接口在std实现/示例/正式文档已清空，保留删除契约测试和历史进展。未运行全量core、四模型数值回归及显式C++/PX4示例；无新性能加速宣称。
2026-10-16：按最终要求完成连续/离散四个 cfg-only Block，全部输出 x_out，删除公开 lpv_state_space 和 scheduling 接口；补充外部 rho(x_out) 自定义 Block 示例与回归。三份状态空间测试共 91 项在全 std 运行中通过，其中 x_out 的 22 项覆盖 NumPy/CasADi/JAX/native、单位、连续端点/离散旧状态及外部状态反馈。全 std 338 项中 336 通过、2 失败，均为 test_ground_contact.py:119 对 plan.param_defaults 仍断言旧列表格式；当前 core 已改为 inline_array payload，此项与本单状态空间改动无关，不在本单修改。教学示例首轮 56 通过/3 跳过/1 失败，唯一失败是新离散脚本产物目录未遵循 backend/artifacts 约定，修正后该脚本两项进程测试通过，全部示例合并证据 57 通过/3 跳过。根 check-packages/check-models/check-toolkit/check-docs 退出 0；文档运行验证退出 0，27 个教学脚本全部通过，图示与文档工具单测通过。最后清理共享 LPV 状态名称注释与开发文档骨架的过时 data 字样，重新生成 API 并复验文档门禁。
2026-10-16：最终 API 已按共享配置修正状态名称注释并重新生成，开发文档骨架补齐 x_out；最终 check-docs 退出0。已审核提交路径，排除其他会话 core/native、基准和发布改动。
2026-10-16：用户授权继续修复并提交 GroundContact 的两处测试断言。当前工作区已有对应改动：使用 PAYLOADS.for_json(plan.param_defaults, mode="inline") 还原数值后比较，保持参数路径/布局/单位断言。原因是 core 的 fr.param 声明改由 PAYLOADS.externalize 包装默认数组，小数组为 inline_array、大数组可为 external_array；直接比较旧列表会失败，而参数数值契约未改变。沿用现有修改，GroundContact 全部10项已通过，开始完整 std 回归。
2026-10-16：完整 std 回归结束：338 passed, 1 warning in 131.64s，退出0；唯一警告来自 CasADi NumPy 兼容行为的 FutureWarning。GroundContact 两个参数化用例先展开 payload 再比较原默认数值，参数路径、布局、单位断言保持；ruff check 与 format --check 通过。此前两项失败已解除，提交仅包含该测试文件及本记录。
2026-10-16：用户要求修复剩余 CasADi FutureWarning。先前以 -W error::FutureWarning 精确定位 test_signal_blocks.py 的 np.linalg.det(rotation_matrix)，输入为 CasADi DM。现在在测试数值检查边界通过 model.to_numpy 显式转换旋转矩阵；对该回归增加 FutureWarning 转错误标记，防止重新引入旧式 NumPy/CasADi 混用。test_signal_blocks.py 在 -W error::FutureWarning 下19项通过、无警告；ruff check 和 format --check通过。不改全局 CasADi 模式、不屏蔽警告。本次不重复完整 std，沿用上一提交338项通过证据，新增窄回归覆盖唯一变化。

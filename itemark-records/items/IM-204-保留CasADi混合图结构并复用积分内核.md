---
id: IM-204
kind: work
group: core
title: 保留CasADi混合图结构并复用积分内核
status: done
completion_note: MX主图、共享积分和默认auto Block策略贯通；配置、报告、缓存、符号视图与相关回归交付。
completion_evidence: packages/fly_ruler/tests/core/test_casadi_block_policy.py; packages/fly_ruler/tests/core/test_casadi_hybrid_graph.py; packages/fly_ruler/benchmarks/compilation/2026-10-16-hybrid.json; docs/guide/components/core/03-compile.md
---

## 目标

A：在CasADi后端保留矩阵、资源与函数调用结构，让discrete/flow共享积分内核，并提供默认auto的Block级SX/MX编译策略和精确路径覆盖，降低大型模型native编译成本。保留model.sx/model.mx及原有符号变量打包、数值与AD入口。实现由上游会话负责；模型作者继续使用现有Signal DSL，不新增SX小函数、不维护FLEXOP专用补丁。

## 验收

- 使用含运行参数的合成56×544矩阵乘法验证：保留张量/循环表示，不再生成约9万行直线标量乘加；不能冻结参数默认值来达标。
- 四个RK4阶段调用同一个动力学Function；discrete固定dt与flow可变h复用积分函数体，而不是各复制一份巨大展开图。仍在不同阶段状态上分别计算，不缓存旧状态的动力学结果。
- 值、Jacobian、JVP、VJP、HVP及SX调用方穿过MX函数的导数对照通过；保留自定义算子的能力/最高阶数声明，不用数值黑盒冒充可AD内核。
- 复用现有零时长flow、Memory步初/步末采样、提交前端点输出、SO3切空间/几何积分、NumPy/CasADi及native、序列化恢复等相关回归。不能把传感器观测重新带进每个动力学阶段。
- 报告最大函数规模、冷编译墙钟、峰值RSS与稳态步进时间。保留Release/O3、不启用fast-math；降低优化等级或提高内存上限不作为解决方案。
- 新增默认auto行为回归：小型纯标量Block选择SX，带矩阵/插值/稀疏资源Block选择MX；覆盖成本阈值两侧及共享节点去重，核对实际生成函数表示/调用结构，不只检查配置常量。
- 精确路径SX/MX覆盖实际改变同一Block的生成表示，数值和Jacobian/JVP/VJP/HVP与独立公式一致；不同覆盖或mode不会误命中旧缓存，保存/恢复后报告与行为一致。
- 未知路径、System路径、非法模式及强制SX不支持的算子有清楚diagnostic；被prune的合法Block路径与真实不存在路径区分。
- 原model.sx/model.mx的符号变量打包、两种调用方的一/二阶AD及现有资源/自定义算子能力不退化；不删除或改名这两个入口。
- 自动选择与显式覆盖下，复用原Memory/SO3/零时长flow/提交前后观测等行为测试；验证Block封装没有把观测带入RK动力学切片，也没有重新引入大参数运行期复制。

## 当前下一步

A已完成。按用户追加授权继续IM-206；FLEXOP完整模型性能与源验收由独立模型项目完成，不修改该目录。

## 实现入口与推荐结构

当前MX主图、共享RHS/积分及行主序矩阵优化已有实施进展，见本记录进展；以下是在现有成果上新增Block策略的入口：

- packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py及公共导出：新增CompilerSpec.casadi和CasadiOptions，默认block_mode=auto、overrides空映射，保持现有构建入口。
- codegen/python/analysis.py及generator.py：从现有IR建立一次Block策略计划，按同一Block决策分别生成各求值阶段函数，继续消费dynamics/observation/start/end切片。
- codegen/casadi/functions.py：保持MX整机主图、共享dynamics/flow调用和必要的观测裁剪；局部SX由Block策略生成，不把整个模型统一expand。
- codegen/python/casadi_lowering.py及资源/provider：继续使用已有DM常量与MX支持，显式记录SX可生成能力与保护结构；auto不将带结构运算的Block展开，但用户显式SX按可支持能力处理。
- runtime/model.py及functions.py：保留model.sx/model.mx与原符号视图/VariableView/function_set契约，无删除迁移。
- artifact/cache/报告：同一策略计划用于生成、持久化、恢复与native/C导出；保持运行参数、行主序与工作区，不每步全量复制p。

最新配置接口和auto判定以本记录“用户最终决定与配置接口”“auto的确定性判断规则”为准，取代起始阶段“先不提供公开策略配置”的建议。

## 积分时序契约

当前两种入口都使用同一配置的积分法（FLEXOP为RK4），并非两种方法：

```text
flow(t,x,xd,u,p,h): 保持xd和u，连续推进h；h=0严格返回x。
discrete(t,x,xd,u,p):
  start = sample_start(t,x,old_xd,u,p)
  x_next = flow(t,x,old_xd,u,p,dt)
  end,y,effects = finalize(t+dt,x_next,old_xd,u,p)
  xd_next = pack(start,end)
```

Python层已有discrete→flow调用；需要在CasADi Function图保留调用，不是只重构Python helper。discrete.y依然是离散历史提交前端点输出；提交后观察是独立连续求值。

## 已有证据与复现

- models/fr_flexop/docs/native-codegen.md、docs/upstream-codegen-design.md（均相对于models/fr_flexop）：完整诊断与方案。
- models/fr_flexop/docs/data/native-codegen-diagnosis.json：旧候选非线性C为36.17MB、最大函数635038行；内部LPV为176.81MB、最大函数1435711行。单个Clag@z从SX的92119行降为MX的196行，数值误差均约6.22e-15。
- 在models/fr_flexop运行`uv run python scripts/probe_hybrid_ad.py`：完全合成数据，无MAT/SLX；检查一/二阶AD、SX调用MX、序列化与生成C。结果docs/data/hybrid-ad-checks.json，最大差约3.55e-15。
- [[IM-191]]已完成声明IR深拷贝/预算及GPS边界研究；本项处理的是后续CasADi标量化和native大函数，不把更早的IR指数复制与本项混成同一个故障。
- [[IM-125]]、[[IM-159]]的资源混合AD与融合验证是应保留的已交付语义。

## 范围边界

本项优先。B的资源/稀疏能力另项管理；C的编译单元拆分后置，本项不做正则切C或另建一套编译平台。FLEXOP的GPS测量定义变更由独立模型项目管理，不是通用编译器修复的前提。

## 进展

2026-10-16：用户要求将A/B写入本地IM并自行实现；此处交付实施任务，不创建GitHub工单，不修改SDK代码。
2026-10-16：本会话按用户授权接手A/B，无subagent；先完成MX追踪及共享RHS/积分，再完成紧凑线性资源与通用CSR算子。FLEXOP只读参考，不修改；不提交或发布。
MX系统追踪、DM常量/零构造、MX Jacobian查询已实现；RHS来自既有dynamics slice，RK stage复用单个dynamics_fn，flow/discrete共享flow_integrated与零时长MX switch。顶层四输出装配不强制never_inline，避免四阶cubic AD生成无用输出导数；独立复现C从退化的7.32MB回到2.267MB，与0.1.3的2.266MB同规模，并增加3MB上界回归。线性化状态映射改为复用工作点C0，修复MX保留调用后暴露的遗漏u符号问题，有输入相关映射回归。
56×544动态参数矩阵三进程中位：冷compile19.34→3.74s，构建最大子进程1085→370MiB，最大C函数91985→53行；稳态13.46→24.67微秒，保留运行时间代价。原始系列packages/fly_ruler/benchmarks/compilation/2026-10-16-hybrid.json；Rust229项通过，正在完成最终core/相邻回归。
最终细化：MX QR默认无eval_sx，solve/inv现按静态形状共用保留调用的MX求解叶函数，支持SX调用方一/二阶AD、序列化与独立生成C，不改成数值黑盒。完整core复验1137项中唯一INDI失败由此修复；solve/inv、INDI、operation conformance、artifact等238项定向通过。
行主序矩阵乘法按AB=(B.T@A.T).T降低，消除整张参数矩阵的运行期转置；真实生成C的continuous工作区从30576降为57个实数。最终三进程矩阵冷compile19.34→3.67s，稳态13.46→13.95微秒；中间24.67微秒版本保留于raw earlier_candidates，已由最终布局版本替代。几何/采样/flow/内置算子等行主序回归唯一失败是把解释器sz_w误当C工作区，已改核对真实*_work并通过5项混合图测试。
2026-10-16：用户追加确认本版Block级MX/SX策略，默认auto（覆盖此前默认MX提议），保留model.sx/model.mx。明确CasadiOptions(block_mode,overrides)、精确Block路径覆盖、保守auto规则、缓存/报告和原符号接口验收；由当前上游A/B实现会话继续落地，本会话仅更新设计和交接，不修改SDK源码。
- 2026-10-16：已将最新默认auto/保留model.sx与model.mx的设计发送到实际A/B实现会话“分析 fly_ruler 编译加速方案”（threadId=01a13345-5a2c-7153-920d-0a89d7ad2181）；消息工具确认投递成功，实现验收仍由该会话续写，本次不标记完成。
- 2026-10-15：默认auto与精确Block覆盖已实现，包含不可变CasadiOptions、一次策略计划、阶段SX/MXFunction、缓存身份与持久化报告；保留原sx/mx视图。16项策略与9项共享图/AD测试通过；完整core1163项中两处旧源码布局/长度断言已按真实执行层修正并定向8项通过，其余通过（51项条件跳过）。core strict检查、142项相邻std、示例、四模型及根分组检查通过。默认auto三进程矩阵冷compile19.34→3.96s，最大子进程约1085→370MiB，最大函数91985→53行，C工作区57实数，稳态13.46→14.12us。原始系列已更新，C字节与auto接入前相同。
- 2026-10-15：2026-10-16：无输入常量Block显式转换输出域，确保强制MX/SX的真实Function类型；同Block完全相同程序与依赖的阶段复用函数体。四入口联合序列化保留缓存/加载后的共享函数身份；新增表示/阶段测试及混合图共29项、C单元与artifact集成46项通过。最终A/B/C三进程矩阵冷compile4.09s、稳态13.94us，C工作区仍57实数。
- 2026-10-15：最终联跑core/std/release/examples共1447项通过、54条件跳过、2子测试通过；符号表示/共享函数/加载与生成C、数值AD回归通过。根分组静态检查、四官方模型回归和文档门禁通过。

## 相关事项

B由[[IM-205]]追踪；用户后续已授权并完成C公共C发射与分单元构建，见[[IM-206]]。FLEXOP真实模型的接线、完整轨迹与性能验收留在独立模型仓，不修改该目录。

## 用户最终决定与配置接口

用户确认保留model.sx/model.mx，不删除相关视图或function_set.sx/mx；它们决定调用方的符号输入/输出与变量打包，不决定内部Block采用哪种表示。内部整机、RHS与积分装配仍使用MX图。新增配置只决定Block计算函数的表示。

公开接口确定为：

```python
compiler = fr.Compiler(fr.CompilerSpec(
    casadi=fr.CasadiOptions(
        block_mode="auto",  # Literal["auto", "mx", "sx"]，默认auto
        overrides={
            "Root.actuator": "sx",
            "Root.fm.structure": "mx",
        },
    ),
))
model = compiler.compile(builder, target=fr.targets.casadi)
# 原model.sx/model.mx调用方式继续可用。
```

- CasadiOptions为有类型的不可变编译配置，导出到fly_ruler_core公共入口；CompilerSpec.casadi用default_factory构造，不共享可变默认值。overrides在构造时防御性复制为不可变映射。
- 只有block_mode和overrides两个用户字段。overrides的键为完整、精确、大小写敏感的Block实例路径，值为Literal["mx", "sx"]；不支持System路径、通配符或子树继承。不存在/非Block路径和非法枚举明确报错。验证基于原声明IR的Block集合，被prune的合法Block不误报不存在，但报告其未进入产物。
- 优先级：精确override > block_mode。mx/sx是相应Block函数的强制表示；sx无法生成时用结构化diagnostic报告Block和不支持的运算，不静默改为MX。显式SX可展开但代价大时仍遵从请求并报告规模。
- block_mode="sx"不表示把整机主图、资源、RHS和积分装配全部展开；这些共享调用边界仍按现有A方案保留。配置只影响CasADi及由该函数图派生的native/C输出；NumPy/JAX/Torch不据此改变数学、时序或布局。
- 不新增model.graph、用户自定义SX kernel清单、全局expand开关或第二份物理模型。

## auto的确定性判断规则

第一版以Block为决策单位，同一Block各求值阶段采用同一决策、分别生成函数；不在Block内部切SX岛，不跨Block自动合并，不进行运行期试编/测速选优。

在现有prune/dependency slice之后，对该Block实际参与产物的纯计算依次判断：

1. 有显式override，直接使用指定mx/sx；否则block_mode为mx/sx时使用该强制策略。
2. auto下若包含保护性结构，选择MX。第一版保护集合为：矩阵乘法/线性求解/分解、sparse_matvec、插值资源调用、循环/scan/fold、积分或嵌套大型函数调用。为保持规则简单，matmul第一版不区分3×3或大矩阵；用户可显式将小Block指定SX。
3. 若包含未声明可SX生成/展开的算子或不透明自定义调用，选择MX。使用能力声明和运算白名单判断，不能靠捕获任意展开异常作静默fallback；原最高AD阶数与provider能力仍有效。
4. 对剩余白名单纯运算估计标量展开成本。唯一表达式节点去重计数；逐元素一元/二元/选择运算按输出元素数计，sum等归约按实际参与元素与加法数计，reshape/静态切片/转置等索引映射不计算术成本；不展开参数默认数值、不将默认零当结构零。按Block各参与阶段的总成本判断，不能只看输出shape或Python代码行数。
5. 第一版内部预算为1024个预计标量运算，成本<=1024选择SX，超过预算选择MX；无法静态估计也选择MX。1024是初始保守编译策略，不是运行速度保证，不做用户可调字段；若实现证据需要调整，由实现者说明并更新策略版本/记录。

MX/SX选择不改变原phase1/phase2、dynamics/observation/start/end切片、Memory采样提交或effects顺序。小Block的SX Function由编译器从原IR生成，用户不需要具名Python小函数。Block函数接收实际符号依赖，不能固化运行参数；也不能在每次调用全量复制大p向量，保持已有行主序与工作区优化。

## Block策略计划与兼容要求

- CompilerSpec/公共导出新增CasadiOptions；在既有_PythonPlanAnalysis或相邻CasADi分析中建立一次Block策略计划，保存path、effective_mode、选择来源、原因、估计成本与预算。不要在每个RK阶段重新做策略判断。
- 默认auto、显式覆盖及最终策略计划贯穿编译、native转换、导出、序列化恢复。配置的规范化表示（覆盖键排序）及auto策略版本进入缓存标识；策略变化不可命中旧产物。
- 每个Block各求值阶段从原IR/现有生成表达式构造对应MX/SX Function，在原MX主图按原依赖接回。表示选择与内联策略分离，不能因强制SX就破坏共享RHS/积分边界，也不把所有小函数强制永不内联。
- 编译报告展示Block路径、MX/SX、explicit override/default/auto原因、估计成本/预算；合法但裁剪掉的覆盖标为pruned。无阈值面板、无默认模型运行时调优。
- 原model.sx/model.mx、各自VariableView的build/read/default与类型契约、function_set符号接口、数值入口全部保留；不得以默认内部MX为理由要求调用方改写为原始ca.Function或手工拼平向量。

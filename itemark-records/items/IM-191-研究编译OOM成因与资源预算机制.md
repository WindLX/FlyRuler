---
id: IM-191
kind: work
group: core
title: 研究编译OOM成因与资源预算机制
status: done
completion_note: 完成受限最小复现、内核OOM核对、当前GPS CasADi/JAX边界测量和通用资源治理方案；根因风险定位到声明IR深拷贝早于Compiler.compile，未实现产品修改。
completion_evidence: packages/fly_ruler/rust/src/ffi/authoring.rs:555；codegen/python/expression_program.py；本项研究表格与官方资料；build/oom-research/probe_tree.py、tree-18-capped.log、probe_gps.py、gps-1000.log、probe_gps_compiler.py、gps-compile-1000.log、probe_gps_jax.py、gps-jax.log；2026-10-15 18:57 global_oom与19:03受限scope CONSTRAINT_MEMCG内核日志。
---

## 目标

研究FLEXOP GPS递归展开引发Linux OOM的可能路径，提出通用构图预算、限额隔离与循环表示方案；本轮不实现编译器行为修改，不修改独立FLEXOP项目。

## 验收

核对内核OOM记录与实际源码；在受限子进程中测量表达式增长及当前GPS后端循环行为；交付可核证据、机制边界和实施优先级。历史GPS原始出事版本未保留在本项，不能把合成复现写成原模型逐行重放。

## 当前下一步

研究完成，等待用户决定实施范围。建议先做声明期展开预算与诊断、受限建模/编译进程，再做声明IR的DAG持久化及后端循环边界保留；不先增加通用控制流API。不自动提交、推送或修改发行版。

## 进展

2026-10-15：用户确认疑似fr_flexop GPS递归展开并被Linux kill。核对本机18:57:04内核日志，global_oom杀死Python PID3251987，anon-rss=79111372KiB（75.45GiB），当时4GiB swap仅剩12KiB；日志没有模型命令行，不能由此单独证明对应GPS。当前GPS源码已经采用call/CasADi fold/JAX while_loop。

## 历史进展

## 结论与源码证据

1. 问题可能早于Compiler.compile。`SystemDefinition.build`先执行声明回调：packages/fly_ruler/python/fly_ruler_core/api/definitions.py。`ExprNode`是递归值树，args为Vec<ExprNode>，Signal.expr为Box<ExprNode>：packages/fly_ruler/rust/src/ir/expr.rs。`PySignal.to_expr_node`深克隆self.expr；binary转换两个操作数后构造新树：packages/fly_ruler/rust/src/ffi/authoring.rs:555-565,614-620。重复使用上一轮中间量会复制整棵子树。
2. 现有SSA消重在后端生成阶段：packages/fly_ruler/python/fly_ruler_core/codegen/python/expression_program.py。它降低生成源码的重复，不能追回此前声明/序列化已产生的树副本；expr_id是逻辑身份，不代表共享内存。
3. 默认缓存定位先完整转换带表达式IR并序列化内容键：packages/fly_ruler/python/fly_ruler_core/artifacts/store.py:436；编译入口先locate_program再检查manifest：packages/fly_ruler/python/fly_ruler_core/compiler/compiler.py:315。缓存命中仍有此前构图/转换成本，缓存不是此类OOM的隔离措施。
4. 当前GPS provider使用纯函数call，CasADi为MX step.fold(limit,{})，JAX为lax.while_loop：models/fr_flexop/src/fr_flexop/math/gps.py（独立项目现有源码，只读）。但FlyRuler canonical CasADi构图入口为SX：packages/fly_ruler/python/fly_ruler_core/codegen/casadi/functions.py:215。实测同一provider在SX调用中展开，MX调用保持函数边界。
5. CompilerSpec没有内存/节点预算；NativeBuildOptions.parallel_jobs只控制后面的cmake --build：packages/fly_ruler/python/fly_ruler_core/targets.py、codegen/casadi/builder.py。减少构建并发不能约束声明树与后端符号构图。

## 安全最小复现

所有探针只运行本次创建的命令；通过systemd用户scope限制内存与swap，没有再次触发全机OOM。合成探针使用工作区Python3.12.11、当前core源码；GPS使用FLEXOP独立Python3.14环境、已安装fly-ruler0.1.2、CasADi3.8.1、JAX0.11.2。不同环境的绝对RSS不用于性能对比。单次观测，不作为稳定性能基准。

合成声明每轮`z = fr.math.sin(z) + fr.math.cos(z)`，只涉及一个输入与一个输出，没有AD、native或JAX编译。4/8/12轮完整编译NumPy，16轮只构图；每个样本独立进程，峰值是进程累计高水位。

| 迭代数 | System.build峰值MiB | IR JSON字节 | 编译结束峰值MiB |
| --- | ---: | ---: | ---: |
| 4 | 84.79 | 14176 | 93.05 |
| 8 | 88.83 | 216676 | 101.81 |
| 12 | 104.13 | 3456676 | 217.76 |
| 16 | 347.70 | 未序列化 | 未编译 |

每增加4轮，JSON约增大16倍，符合重复子树的指数增长。将目标设为18轮、MemoryMax=512M、MemorySwapMax=0时，完成第16轮后在声明期被杀（退出137）；内核明确记录CONSTRAINT_MEMCG且oom_memcg为本次独立flyruler-oom-research-probe.scope。该回路证明当前接口可在进入Compiler.compile前耗尽内存，不是历史GPS事故的逐行重放。

复现命令（在工作区根）：

```bash
systemd-run --user --scope -p MemoryMax=512M -p MemorySwapMax=0 \
  timeout 30 .venv/bin/python build/oom-research/probe_tree.py 18 build/oom-research/cache-18
```

证据：build/oom-research/probe_tree.py、tree-{4,8,12,16}.log、tree-18-capped.log。该命令预期触发自身scope的OOM；日常研究使用4/8/12轮成功样本即可，不必反复触发。

## 当前GPS后端边界实测

ECEF输入固定[4000000,1000000,4800000]m，a=6378137m，e2=0.0066943799901413165，tolerance=1m。以下均核对当前NumPy provider原始值（rtol=1e-12,atol=1e-8），并生成实际C源码；不执行C/C++机器码构建。MX节点数为外层函数n_nodes，不是全部嵌套函数的总节点数，附C源码尺寸避免误解。

| 上限 | MX外层节点 | MX C字节 | SX节点 | SX C字节 | 进程峰值MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 3 | 9531 | 31 | 4114 | 105.26 |
| 10 | 3 | 12188 | 484 | 12523 | 105.94 |
| 100 | 3 | 16294 | 5074 | 110552 | 107.05 |
| 1000 | 3 | 20320 | 50974 | 1218523 | 124.25 |

直接通过FlyRuler编译仅含当前GPS call的最小CasADi系统：10/1000次上限的IR JSON为2489/2491字节，构图均约0.2ms，端到端构图+compile单次为61.4/122.6ms、峰值116.08/124.57MiB；值对拍通过。它说明当前call已避开DSL指数复制，不代表完整FLEXOP模型、native或GPS高阶AD已验收。

证据：build/oom-research/probe_gps.py、gps-{1,10,100,1000}.log、各目录gps_MX.c/gps_SX.c；probe_gps_compiler.py、gps-compile-{10,1000}.log。

JAX CPU float64当前GPS provider：10/1000次上限均为26条外层Jaxpr方程，StableHLO均10160字节，原始值对拍通过、JIT JVP结果有限；同一进程单次端到端约0.151/0.132s、峰值312.22/316.72MiB，不能把第二次进程已预热的差异解释为速度改善。实际jacrev请求得到动态while_loop不支持reverse-mode的明确ValueError，与当前provider只声明jvp而非vjp一致。JVP本轮仅检查可执行及有限，不是导数精度验收。

证据：build/oom-research/probe_gps_jax.py、gps-jax.log。

## 机制优先级与验收建议

### 第一批：在分配大树之前拒绝，并隔离不透明后端

- 声明层预算需从System.build开始生效，而不是仅新增CompilerSpec字段。每个表达式维护可快速组合的展开节点数和深度，新增操作在克隆操作数前用饱和/检查算术判定；对构建器整体维护累计预算。不能每次为计数再完整遍历大树，也不能仅限制唯一expr_id数量：合成循环的唯一算子仅随迭代线性增加。
- 编译入口在schema物化、完整JSON、后端factory、符号AD和C生成前做相应预算/诊断。记录Block完整路径、算子、预测展开规模、实际限额与阶段；不要为输出错误再打印整棵表达式。
- 阶段记录增加节点/深度、payload字节、生成源码字节、RSS与进程树内存。进程内RSS采样是软观测，不能保证阻断单次Rust/C++大分配；Python tracemalloc不覆盖所有Rust/CasADi/XLA内存。
- Linux受限worker用cgroup v2的memory.max及swap限额覆盖建模/编译及工具链后代。调用方在限制组外，保存最后阶段与限额、检查memory.events的oom/oom_kill，区分资源超限与外部SIGKILL；退出137本身不足以断言OOM。先提供应用显式启动的命令级隔离，不把provider函数pickle或改为artifact自动导入任意模块。
- SIGKILL不可捕获；catch MemoryError只能处理部分分配失败。Rust默认分配失败也可能终止进程，不能承诺原地恢复。memory.high仅回收/节流不是硬上限；RLIMIT_AS限制虚拟地址空间、不是RSS，可能影响JAX/CUDA映射，不应冒充物理内存限制；现代Linux的RLIMIT_RSS不提供此硬限额。
- 预算阈值先用官方模型规模校准，配置允许显式提高；不凭空把Python循环统一截成100次。不能在超限时静默降低迭代上限、容差、精度、AD能力或更换backend。
- 验收：合成共享递归在深拷贝前抛可定位的预算异常；平常官方模型保持值/缓存/inspection行为；受限后端worker在超过限额时父进程存活、不发布半成品且锁可恢复；用户自定义factory也在隔离范围；晚于compile的JAX JIT需显式纳入受限运行边界。

### 第二批：让共享表达式真的共享

- 声明IR使用arena/NodeId或共享不可变节点，节点构造复用引用，不深拷贝完整子树；后端SSA继续承担语义CSE。
- 持久化采用节点表+引用，schema转换、内容键、load及inspection共同消费DAG。只把Box换成Arc而仍递归展开写JSON，会把OOM移到缓存定位而没有完成修复。
- 改变artifact/plan结构时明确schema版本及迁移边界；同语义模型的键要确定且跨进程一致。资源限额本身不改变数值语义，通常不进内容键；会改变生成实现的展开策略或provider实现修订需要进入现有身份机制。
- 验收：共享递归的构图、持久化与读取规模随唯一节点近似线性增长；不能仅验证生成源码变短。

### 第三批：保留迭代边界，不先造通用控制流平台

- 当前call机制已足以让用户实现GPS类后端迭代。先处理CasADi外层SX触发函数展开的问题，评估保留调用节点/MX边界并验证symbolic AD及native C生成，不一刀切把全部后端或所有函数转MX。
- JAX的静态迭代可用scan/静态fori_loop；动态提前停止while_loop支持前向路径，但反向能力要明确。必须保留GPS原停止条件和分支语义，不能把容差迭代替换为另一数学问题来省编译。
- DAG消除表达式复制，但真正展开1000次仍有1000份计算。若大量模型都需要结构化循环，再考虑通用IR循环及逐后端能力，当前不是最短落地路径。

## 官方资料

- Linux cgroup v2：https://docs.kernel.org/admin-guide/cgroup-v2.html （memory.current包含后代、memory.high节流、memory.max硬限制和memory.events）。
- systemd资源控制源码：https://github.com/systemd/systemd/blob/main/man/systemd.resource-control.xml （MemoryHigh/MemoryMax/MemorySwapMax）。本机systemd-run用户scope已实际使用并验证。
- Python signal：https://docs.python.org/3/library/signal.html （SIGKILL不可捕获/屏蔽/忽略）。
- Linux getrlimit：https://man7.org/linux/man-pages/man2/getrlimit.2.html （RLIMIT_AS与RLIMIT_RSS边界）。
- CasADi：https://web.casadi.org/docs/ （4.2 MX/SX转换内存开销、4.7 fold/mapaccum）。
- JAX scan：https://docs.jax.dev/en/latest/_autosummary/jax.lax.scan.html （Python循环展开、scan循环原语）。
- JAX while_loop：https://docs.jax.dev/en/latest/_autosummary/jax.lax.while_loop.html （动态图循环不支持普通reverse-mode）。

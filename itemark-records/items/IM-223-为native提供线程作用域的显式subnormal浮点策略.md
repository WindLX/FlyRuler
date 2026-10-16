---
id: IM-223
kind: work
group: core
title: 为native提供线程作用域的显式subnormal浮点策略
status: done
completion_note: 已实现默认inherit的统一执行策略，native scalar、batch/OpenMP及独立C++共享线程作用域FTZ/DAZ guard，并同步身份、归档与文档。Linux完整验证及基准完成；v0.1.5增加Windows最终wheel的MSVC scalar/batch两种策略、数值与保存恢复验收。
completion_evidence: Linux专项21项通过；Rust231项通过；完整core/std/release首跑1706通过、51跳过，2项旧模板fixture路径/变量未同步导致失败，修复后这2项复测通过（保留首跑及复测日志）；示例58通过3显式环境跳过，文档引用脚本28通过；根check-packages/check-models/check-toolkit通过，check-docs格式修正后单独复跑通过，API漂移/core最终检查通过。基准完整系列在packages/fly_ruler/benchmarks/compilation/2026-10-16-subnormal.json；原始报告与日志在build/im223-linux-20261016/。；v0.1.5完整根级pre-commit通过；packages/fly_ruler/build/release-v015/evidence/windows-subnormal-publish/
---

## 目标

统一subnormal策略语义，默认inherit；为native、batch/OpenMP和独立C++提供显式、线程作用域内的flush_to_zero，保持模型ODE、状态/参数布局、Memory和积分方法不变。用同一组合成模型核对其他backend实际行为，同步测试、示例和所有受影响文档；按用户要求仅进行Linux实机验证，不启动Windows VM。不使用subagent；本轮按用户明确要求提交相关修改。

## 用户收益与问题证据

FLEXOP下游IM-36已定位：544维Roger lag按8组×68排列，每组末12个舵面分量无持续速率输入，从保存配平初值约1e-26..1e-23衰减；50mps/1ms下最快组0.622s、最慢组4.862s进入subnormal。5.5s时96项进入该区间，84项与500步前相同。主要代价在Clag(56,544)@z及RK4四个RHS阶段，而非宿主对象增长或纯观测。

同一晚期快照、i9-14900K、CPU0、GCC/g++ Release/O3，冻结输入后交替3批计时：

| 入口 | 原subnormal快照 | 只清零诊断副本中的subnormal |
| --- | ---: | ---: |
| 整机discrete_fn | 717.9us | 97.5us |
| observe_fn | 5.44us | 5.44us |
| 原AeroLag RHS | 6.12us | 3.78us |
| 原AeroLoads输出 | 141.9us | 17.7us |

另一个一次性诊断进程仅改变当前线程MXCSR，再调用相同native核/相同输入：preserve723.7us、仅FTZ353.5us、仅DAZ109.4us、FTZ+DAZ99.2us。单步x最大绝对差5.4e-323，xd/y差均0；退出后原MXCSR恢复。此为冻结快照/隔离核，不是含UDP录制的实时吞吐或通用长期误差保证。

来源：models/fr_flexop/docs/subnormal-performance.md；models/fr_flexop/docs/data/subnormal-diagnosis.json；models/fr_flexop/scripts/diagnose_subnormal.py。下游诊断已提交60ce748，不复制受限矩阵/原MAT到上游合成测试。

## 配置接口与默认契约

用户已确认：NativeTarget、NativeBatchTarget和CppTarget增加denormal_mode: Literal["inherit", "flush_to_zero"]，默认inherit不读写调用线程浮点寄存器。flush_to_zero在支持的x86_64目标临时启用FTZ+DAZ，退出恢复原控制位并保留新sticky异常标志；未知值与不支持的显式策略清晰报错。Px4Target首版仅允许inherit。策略属于目标执行语义，不放入数学Block或NativeBuildOptions；不自动改变NumPy/CasADi/JAX/Torch环境，其他backend用相同合成探针对拍实际行为。

## 实现边界

1. 在实际public数值入口的调用边界加小型RAII/等价guard，覆盖continuous/constrain/discrete/flow/observe；先保存调用线程原控制位，应用策略，调用内核，最后恢复。不要修改生成数学表达式或每个dot函数。
2. Python主线程、shared-library加载器、PyInit、全局静态构造器或编译器main启动对象都不是正确的设置位置。FLEXOP实际在ThreadPoolExecutor的physics线程执行；单线程主进程演示不能证明服务生效。
3. batch/OpenMP必须覆盖每个实际工作线程。OpenMP线程池可能已存在，不能依赖线程创建时继承环境；每个worker结束必须恢复原策略，不能泄漏给同池后续模型。
4. 嵌套/交替inherit与flush模型、并发调用、线程池复用、native错误与C++异常退出后均保持正确作用域。只改变FTZ/DAZ控制位，保持rounding与异常mask等其他设置；恢复原策略时不要顺带无说明清除内核产生的sticky异常状态。
5. 优先以x86_64 SSE2/MXCSR实现，兼容GCC/Clang/MSVC；ISA代码集中在backend运行时边界。不得直接向AArch64/PX4发射x86 intrinsic；其支持以目标能力为准。
6. 不开启-ffast-math/-Ofast，不要求objcopy或某种资源部署方式；external_npz与embedded均沿用既有资源ABI。Release/O3不会自动保证正确的线程浮点模式。
7. 编译/目标身份、artifact元数据、save/load与batch恢复包含所选策略。配置默认inherit；当前归档必须记录模式，缺失字段拒绝加载；不同策略不得错误复用同一执行wrapper。文档明确默认inherit继承调用环境与非默认flush的区别。
8. AD仍对应声明表达式；普通数值域的Jacobian/JVP/HVP保持。flush阈值附近的实际机器结果有截断，不能承诺对理想实数图逐位一致，不靠stop_gradient掩盖。

## 验收

- 默认inherit：已有普通值/subnormal输入与原native行为一致；调用前后不改变调用线程的FTZ/DAZ状态。额外测试调用方预先设置非默认模式时仍被保留。
- 显式flush：使用公开固定种子的稳定衰减状态+稠密输出矩阵合成模型复现晚期subnormal；对照已知FTZ/DAZ硬件设置的数值结果。单独覆盖subnormal输入、正常输入产生下溢结果、零/负零、clamp及正常范围数学；不依赖FLEXOP私有数据。
- 增加极端缩放例，例如1e-310乘1e308：inherit可得到约0.01，flush可变成0。验证该策略确实有数值影响，不能把本次飞机的极小单步误差当作所有模型的误差界。
- 在实际线程池工作线程与batch/OpenMP上验证，而非只在main；覆盖线程池预先创建、模式交替/嵌套、并发、多实例和错误退出，核对原控制位与其他fenv设置恢复。
- continuous/discrete/flow/observe及新进程save/load的结果、元数据和缓存身份一致；归档只支持当前schema6/layout2，缺失模式字段拒绝加载。独立C++部署按宣称平台验证；unsupported非默认配置明确失败。
- 自动回归检查值、控制位与隔离，不用易抖的CI耗时阈值当功能断言。独立基准预热后串行记录inherit/flush在普通与晚期subnormal快照的完整时间系列、硬件、编译器与选项；区分原核和完整服务范围。
- 正式文档/API/示例解释两种模式、作用线程、平台支持、默认兼容及AD/精度边界。下游在上游就绪后另行接入并验收长时受迫/撤回舵面、96测量/Memory及实际server lag；本工单不改下游生产模型或启用策略。

## 与已有工单的关系

IM-221解决按消费者生成纯观测和矩阵查表乘积融合，已完成；本问题属于CPU浮点执行策略，不是新的矩阵算子或再次物化插值。合成测试可复用现有native运行时/共享C发射/资源链，不新建一套积分器或飞机专用kernel。IM-211/IM-214/IM-217的矩阵/SS合同不变。

## 当前下一步

实现与Linux完整验证、基准已完成；v0.1.5发布补充了Windows最终wheel的MSVC scalar/batch两种策略及保存恢复验收。归档兼容条件按最新只支持新布局决定更新，发行由IM-227推进。

## 进展

- 2026-10-16：根据用户要求，将已定位的FLEXOP subnormal问题交接为通用上游任务；生产数学和浮点模式均未修改。
2026-10-16：用户授权按讨论方案实现，默认名确定为inherit；随后取消本轮Windows验证。已确认现有native的5个public wrapper、OpenMP parallel-for、独立C++方法和artifact/config保存位置。
Linux专项19项通过（68.18秒）：5个native数值入口硬件参考对拍、预存OpenMP线程池、宿主并发/嵌套/异常与sticky标志、两种资源部署、新进程保存加载、独立C++双线程实际构建运行、四个其他backend隔离进程探针。此前测试中的硬件oracle只设置主线程无法代表已有OpenMP worker，已修正oracle逐worker配置；生产guard逐worker实现正确。
最终Linux专项21项通过（86.34秒），增加无OpenMP串行batch及普通值/Jacobian/JVP/HVP的独立数学参考；NumPy、CasADi和Torch在本机float64 CPU探针中保留subnormal，JAX CPU返回零，普通平方均为4。用户/开发文档、生成C++ README、API与示例目录已同步；文档check/API漂移通过，引用脚本28项全部成功。
完整包回归定位到2项旧模板单测夹具未同步共享模板目录和DENORMAL_MODE变量（test_native_flow.py），生产入口使用新loader正确。已同步两处夹具，窄回归2项通过（0.34秒）；全量其余项仍在执行，保留最初失败日志，结束后汇总并仅复测失败项。
示例完整测试58项通过、3项显式环境跳过（native示例开关、C++示例开关、PX4工程）；native/C++实际行为由21项专项实编回归覆盖。Rust库231项通过。全量core/std/release的共享C与cubic大核编译仍在执行，尚不开始计时基准以免与本轮回归并发。
Linux串行合成基准完成：i9-14900K/GCC16.2.1，CPU8/10，Release/O3、external_npz、64状态/32稠密载荷，50次预热、5轮交替各300调用。native普通快照中位4.518→4.414us，subnormal快照54.721→4.397us；batch4/2线程普通15.015→15.954us，subnormal114.860→16.740us（inherit→flush）。保存完整系列，主机非独占，不据此推断实际server或精度界。数据：packages/fly_ruler/benchmarks/compilation/2026-10-16-subnormal.json；完整报告、编译缓存与日志：build/im223-linux-20261016/。架构事实登记IM-226。
用户授权提交；补齐示例README与核心总览导航、后端/target职责说明、归档策略校验和subnormal排障；native/C++/PX4示例明确默认inherit，合成native示例实际保存并按相同target恢复对拍。正在运行增量文档与示例门禁，仅提交IM-223所属修改。
提交前按暂存的IM-223源码单独验证，隔离同工作区并行进行的Windows路径修改：专项21项通过（74.76秒），示例58项通过3项显式环境跳过，新增native flush与native-batch inherit示例实际保存/加载对拍均成功；文档check通过，API按暂存源码生成并经正式formatter比较一致。用户要求的相关文档/示例同步已完成。
- 2026-10-16：v0.1.5最终Windows wheel隔离环境中，实际MSVC编译scalar/batch两种策略，执行所有public数值入口并保存恢复对拍，4项通过。极端缩放inherit为0.009999999999999969、flush为0，普通平方均为4。按用户仅新布局决定，旧归档默认inherit恢复条款删除，缺失策略字段拒绝；Linux最新完整core/std/release1727项通过。

## 官方依据

- https://www.intel.com/content/www/us/en/docs/onemkl/developer-guide-windows/2023-2/operating-on-denormals.html
- https://www.intel.com/content/www/us/en/docs/dpcpp-cpp-compiler/developer-guide-reference/2026-0/set-the-ftz-and-daz-flags.html

---
id: IM-223
kind: work
group: core
title: 为native提供线程作用域的显式subnormal浮点策略
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

为native执行提供显式、线程作用域内的subnormal策略，避免稳定衰减系统在长时间运行后因次正规数进入硬件慢路径。保持模型ODE、状态/参数布局、Memory采样和积分方法不变；不在物理Block中加入epsilon截断，不通过全局fast-math开关隐式改变行为。本工单是上游实现交接，尚未实施，不使用subagent。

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

建议在现有NativeTarget与NativeBatchTarget增加同名类型化配置：

```python
NativeTarget(denormal_mode="preserve")       # 默认，保留现有执行行为
NativeTarget(denormal_mode="flush_to_zero")  # 显式选择FTZ+DAZ
NativeBatchTarget(batch_size=8, denormal_mode="flush_to_zero")
```

- 类型为Literal["preserve", "flush_to_zero"]或等价枚举，未知值报错，不增加独立FTZ/DAZ布尔组合。
- preserve不写FP控制寄存器，保留调用线程既有设置与现有调用合同；通常默认环境仍为IEEE逐渐下溢。不得为了这个默认值擅自关闭调用方已设置的FTZ/DAZ，也不宣称替调用者强制重置IEEE环境。
- flush_to_zero在已支持平台设置FTZ+DAZ：subnormal输入按零参与计算，下溢结果清零。它是显式机器数值策略，不是严格IEEE等价优化。
- 模型数学/Block/SS/LPV配置不感知该选项；不新增FLEXOP、lag或阈值专用参数。CasADi/JAX等非native执行继续原行为，不偷偷设置其进程环境。
- 不支持的平台：preserve维持可用；显式flush_to_zero应清晰报不支持，不静默忽略，不用另一个后端兜底。
- CppTarget/PX4部署需要同一语义的明确支持状态与文档；若本轮仅完成x86_64 native，其他部署入口显式拒绝该非默认选项，不将“能生成工程”记作已验证支持。

## 实现边界

1. 在实际public数值入口的调用边界加小型RAII/等价guard，覆盖continuous/discrete/flow/observe；先保存调用线程原控制位，应用策略，调用内核，最后恢复。不要修改生成数学表达式或每个dot函数。
2. Python主线程、shared-library加载器、PyInit、全局静态构造器或编译器main启动对象都不是正确的设置位置。FLEXOP实际在ThreadPoolExecutor的physics线程执行；单线程主进程演示不能证明服务生效。
3. batch/OpenMP必须覆盖每个实际工作线程。OpenMP线程池可能已存在，不能依赖线程创建时继承环境；每个worker结束必须恢复原策略，不能泄漏给同池后续模型。
4. 嵌套/交替preserve与flush模型、并发调用、线程池复用、native错误与C++异常退出后均保持正确作用域。只改变FTZ/DAZ控制位，保持rounding与异常mask等其他设置；恢复原策略时不要顺带无说明清除内核产生的sticky异常状态。
5. 优先以x86_64 SSE2/MXCSR实现，兼容GCC/Clang/MSVC；ISA代码集中在backend运行时边界。不得直接向AArch64/PX4发射x86 intrinsic；其支持以目标能力为准。
6. 不开启-ffast-math/-Ofast，不要求objcopy或某种资源部署方式；external_npz与embedded均沿用既有资源ABI。Release/O3不会自动保证正确的线程浮点模式。
7. 编译/目标身份、artifact元数据、save/load与batch恢复包含所选策略。旧配置/归档缺失字段按preserve保留原入口可用；不同策略不得错误复用同一执行wrapper。文档明确默认preserve继承调用环境与非默认flush的区别。
8. AD仍对应声明表达式；普通数值域的Jacobian/JVP/HVP保持。flush阈值附近的实际机器结果有截断，不能承诺对理想实数图逐位一致，不靠stop_gradient掩盖。

## 验收

- 默认preserve：已有普通值/subnormal输入与原native行为一致；调用前后不改变调用线程的FTZ/DAZ状态。额外测试调用方预先设置非默认模式时仍被保留。
- 显式flush：使用公开固定种子的稳定衰减状态+稠密输出矩阵合成模型复现晚期subnormal；对照已知FTZ/DAZ硬件设置的数值结果。单独覆盖subnormal输入、正常输入产生下溢结果、零/负零、clamp及正常范围数学；不依赖FLEXOP私有数据。
- 增加极端缩放例，例如1e-310乘1e308：preserve可得到约0.01，flush可变成0。验证该策略确实有数值影响，不能把本次飞机的极小单步误差当作所有模型的误差界。
- 在实际线程池工作线程与batch/OpenMP上验证，而非只在main；覆盖线程池预先创建、模式交替/嵌套、并发、多实例和错误退出，核对原控制位与其他fenv设置恢复。
- continuous/discrete/flow/observe及新进程save/load的结果、元数据和缓存身份一致；默认旧归档继续可用。独立C++部署按宣称平台验证；unsupported非默认配置明确失败。
- 自动回归检查值、控制位与隔离，不用易抖的CI耗时阈值当功能断言。独立基准预热后串行记录preserve/flush在普通与晚期subnormal快照的完整时间系列、硬件、编译器与选项；区分原核和完整服务范围。
- 正式文档/API/示例解释两种模式、作用线程、平台支持、默认兼容及AD/精度边界。下游在上游就绪后另行接入并验收长时受迫/撤回舵面、96测量/Memory及实际server lag；本工单不改下游生产模型或启用策略。

## 与已有工单的关系

IM-221解决按消费者生成纯观测和矩阵查表乘积融合，已完成；本问题属于CPU浮点执行策略，不是新的矩阵算子或再次物化插值。合成测试可复用现有native运行时/共享C发射/资源链，不新建一套积分器或飞机专用kernel。IM-211/IM-214/IM-217的矩阵/SS合同不变。

## 当前下一步

由上游实现者确认现有native public wrapper和batch worker边界，按上述默认合同实现类型化策略、thread-scoped guard、归档/平台能力与合成回归。此处仅登记设计和证据，不修改上游代码，不授权自动改为flush默认值。

## 进展

- 2026-10-16：根据用户要求，将已定位的FLEXOP subnormal问题交接为通用上游任务；生产数学和浮点模式均未修改。

## 官方依据

- https://www.intel.com/content/www/us/en/docs/onemkl/developer-guide-windows/2023-2/operating-on-denormals.html
- https://www.intel.com/content/www/us/en/docs/dpcpp-cpp-compiler/developer-guide-reference/2026-0/set-the-ftz-and-daz-flags.html

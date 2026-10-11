---
id: IM-152
kind: work
group: gtm
title: 测量GTM显式cubic仿真与嵌套AD性能
status: done
completion_note: 已交付GTM显式cubic配置、真实气动表与跨后端回归，完成整机、Aero嵌套AD、大表和3D/4D JAX CPU/GPU对照。默认linear保留；给出冷编译/缓存/热调用/轨迹/内存/目录大小和FP32各阶误差，不设置性能门槛。
completion_evidence: models/fr_gtm/src/fr_gtm/config.py; models/fr_gtm/src/fr_gtm/blocks/aero.py; models/fr_gtm/tests/test_cubic.py; packages/fly_ruler/scripts/benchmark_cubic.py; docs/dev/components/gtm/02-aero-data.md; 本地忽略产物build/cubic/*.json（2026-10-11）；根test-models201通过，最终GTM专项5通过
parent: IM-151
---

## 目标

保留GTM默认linear身份，显式选择cubic后对照整机仿真与真实Aero舵效外层AD性能。

## 验收

同构型、初态、输入、RK4及10ms步长的构建/冷编译/缓存/热一步/轨迹耗时和资源内存产物；大表及3D多输出JAX CPU/GPU，FP32与FP64误差分别报告。

## 当前下一步

本项已完成。可据测量决定是否投入CasADi/native高阶AD融合内核；下游另做默认选型、对应样条舵效、case6/Backup/QP与150s闭环验收，本项不实施这些事项。

## 进展

- 2026-10-11：已实跑整机 CasADi/native、真实 Aero 舵效外层 JVP、大表 native 和 JAX CPU/GPU 批量对照。GTM 同构型同初态 RK4/10ms、100步：CasADi热一步55.32→503.82µs，native13.25→142.69µs；cubic CasADi/native终态最大差0，cubic/linear终态最大差0.01137（混合单位向量，分量将在最终记录解释）。GPU FP32四维两处域内探针Hessian最大绝对误差1.22e-4，多轴外推探针0.113；GPU/CPU FP64最大Hessian差1.53e-10。正在串行复测并分开记录外层JVP编译时间。
- 2026-10-11：插值benchmark独立成docs/dev/components/core/13-interpolation-benchmarks.md，原GTM页面改为索引。首版和当前优化的测量样本/精度数据持久化于packages/fly_ruler/benchmarks/interpolation/2026-10-11.json，移除本机产物路径；现行性能与AD实现见IM-154。

## 历史进展

## 测量证据

2026-10-11最终实测：i9-14900K/RTX5090、Python3.12.11、CasADi3.8.1、SciPy1.18.1、JAX0.11.2。标量热调用固定CPU8；JAX CPU用CPU0～15、GPU提交线程固定CPU0。构建/冷编译、大表、批量及Aero JVP用独立进程，GTM热调用和Aero值＋gain在同一进程串行加载对应产物。10次预热、5×1000取中位数，排除JSON写入；GPU同步。GTM full-scale NORMAL、默认一阶发动机、无地面、RK4/10ms、100步1s：native linear/cubic热一步13.181/145.681µs，连续推进1.351/14.585ms；CasADi58.293/594.614µs、5.864/58.477ms。未绑定核的冷编译native26.403/61.535s、CasADi17.299/18.873s；Compiler.compile缓存命中native12.067/13.755s、CasADi12.837/13.877s；显式Compiler.load固定核native0.716/0.963s、CasADi1.278/1.271s。native目录61.5/28.9MiB（含build，排除共享system/plan/assets）。cubic CasADi/native终态最大差0；相对linear的位置分量最大差5.36mm、速度分量0.01137m/s、四元数分量2.51e-5。

真实Aero：native值＋舵效gain热调用23.441/450.232µs；生成C JIT gain＋外层JVP38.768/677.478µs（17.5倍）；native冷编译33.167/122.802s，额外JVP编译14.274/574.385s，子进程峰值RSS2.08/17.73GiB。cubic额外JVP编译计时中曾与其它核的编译/正确性测试并行，属于本机端到端冷编译成本；关键热调用在固定性能核独立复测。原型CPU热调用受调度和并行编译抢占影响，最终采用隔离热窗口，不把受抢占的27/311µs GTM和208µs表JVP写入最终表格。

32×27×4×6、3输出、非等距归一化表：linear/cubic纯值C JIT2.179/7.591µs，native值＋gain4.494/49.811µs，C JIT gain＋外层JVP4.938/94.743µs；声明2.55/7.78ms、native冷编译5.754/11.391s、额外JVP编译1.458/15.695s；目录28.7/9.2MiB，编译子进程RSS371/867MiB。JAX B256 gain＋JVP：3D CPU FP64 0.0888/0.6060ms，4D0.1392/0.8753ms；3D GPU FP32 0.1193/0.1332ms，4D0.1483/0.1650ms。GPU allocator全流程峰值（含完整Hessian探针）：3D80/192MiB、4D96/192MiB。

FP64精度验收；GPU FP32相对CPU FP64两处域内/一处多轴外推探针误差：4D值1.11e-7/1.45e-4、梯度1.93e-6/4.86e-3、Hessian1.22e-4/0.113；3D Hessian2.14e-4/0.0395。GPU/CPU FP64 Hessian最大差3D1.19e-10、4D1.53e-10；native/JAX FP64四维表gain/JVP最大差1.07e-14/3.94e-13。误差为探针数据，非全域上界；不把FP32作为FP64精度替代。

复现脚本：packages/fly_ruler/scripts/benchmark_cubic.py --case gtm|aero|table --method linear|cubic --target native|casadi|jax --output build/cubic/<name>.json；普通GTM用--steps 100 --iterations 1000；JAX仅table/aero，另给--dimension 3|4 --batch 256 --platform cpu|gpu --precision float64|float32。标量固定taskset -c 8，JAX CPU taskset -c 0-15，GPU taskset -c 0。最终大表native为table4-*-native-pinned.json，批量为table{3,4}-*-{cpu-f64,gpu-f32}.json；GTM热复测gtm-*-*-pinned-hot.json用Compiler.load对应manifest后调用同脚本measure，冷编译等来自gtm-*-*.json；Aero JVP来自aero-linear-native-pinned.json和aero-cubic-native.json，值＋gain复测为aero-*-native-pinned-hot.json。CPU8为性能核；早期未绑定核的JSON保留；受抢占的固定核复测文件已被最后独立热窗口的数据替代，过程数字记录于工具输出和本项正文，正式表格采用最后复测。

---
id: IM-200
kind: work
group: core
title: 按实际DAG计量声明预算并测量GTM编译收益
status: done
completion_note: 实际 DAG 预算、循环语义说明、回归和文档完成；GTM cubic 前后基准与数值对拍交付。
completion_evidence: packages/fly_ruler/tests/core/test_compilation_resources.py; packages/fly_ruler/tests/core/test_expression_dag.py; docs/dev/components/core/15-compilation-resources.md; 本记录性能原始系列与 build/oom-research/actual-budget-*.log
---

## 目标

声明预算改为实际DAG节点与依赖深度；保留构建期Python循环语义，不实施自动循环转换或新增控制流算子。以GTM cubic重复测量第一批后与本轮候选的冷编译、缓存命中和直接加载，不修改fr_flexop，不使用subagent。

## 验收

共享递推在默认预算下通过；实际单根节点、深度与累计创建量独立拦截，丢弃的临时表达式仍计入创建量；数值、缓存、失败清理和文档回归通过，提供同条件性能原始系列与中位数。

## 当前下一步

用户已确认本轮实现；相关修改纳入 main 的 v0.1.3 准备提交，发行门禁与本地标签由 IM-201 跟踪。

## 进展

实现实际单根 DAG 节点数与最长依赖路径预算；累计新建声明节点不重计共享体，最终 IR 保留量独立核对同一总量上限。所有表达式登记入口、新建临时节点、重复输出、失败清理和默认预算下共享递推回归通过。Python 循环保持构建期语义，没有新增控制流或 OS 资源管理。user/dev/API 文档及示例已同步。

验证：Rust 228 通过；完整 Python core/std/release 1317 通过、51 环境跳过、2 subtests 通过；教学测试 53 通过、3 外部工程跳过；后加的完整预算入口集 23 例单独通过。根四项 check、API 漂移、图示及 23 个文档教学脚本均通过，最终文案 links/prose/格式通过。原始日志在 build/oom-research/actual-budget-*.log。

最终 GTM cubic CPU float64/RK4/10ms 三次中位：NumPy 冷 compile 4.261→0.281 s、命中 1.858→0.096 s、load 2.601→0.081 s；CasADi 冷 compile 4.743→0.910 s、命中 1.654→0.197 s、load 3.090→0.139 s。连续函数初始点与 5 步 RK4 的跨版本/后端值对拍通过（rtol=atol=1e-12）；完整原始系列及计量条件见下节，数值脚本 build/oom-research/gtm-validate.py，输出 */rk4-five-steps.npy。

## 历史进展

初轮候选完成三次对照后，为系统表达式装配新增封口 IR 保留量核对，并对最终候选重新采样。最终计时替换初轮候选，基线系列复用相同输入的有效测量。验证执行包装曾误用 zsh 只读 status 变量，末尾返回 1；各 just/pytest 的完整通过结果保存在对应日志中。

## 性能原始系列

基线为 316275d 的隔离 release wheel（第一批后、共享 DAG 前），候选为 9a6170f 加本轮改动的 release dev 扩展；相同 Python 3.12、GTM cubic、CPU float64、RK4 dt=0.01、相同默认构型，OPENBLAS_NUM_THREADS=1、OMP_NUM_THREADS=1。每组 3 个独立进程，串行采样；未绑定核心或取得机器独占。冷 compile 使用空 artifact 缓存，不含前面的 System.build；命中紧接冷 compile；save 不计入任何一列；load 从已保存 artifact 恢复。下表单位秒，保留原始系列，不用不同日期探针作倍率基准。

| 版本 | backend | 次序 | build | 冷 compile | 命中 compile | load |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| before | casadi | 1 | 0.158221481 | 4.742512896 | 1.642762089 | 3.203670421 |
| before | casadi | 2 | 0.181971684 | 4.792706398 | 1.653551737 | 3.089642584 |
| before | casadi | 3 | 0.195843443 | 4.542584206 | 1.684561062 | 2.536580989 |
| before | numpy | 1 | 0.167891759 | 4.261362718 | 1.604241327 | 2.609429313 |
| before | numpy | 2 | 0.163780940 | 4.139692234 | 1.857887518 | 2.600886787 |
| before | numpy | 3 | 0.172463000 | 4.344069006 | 1.938480355 | 2.546608783 |
| after-final | casadi | 1 | 0.027422972 | 0.909902279 | 0.197428798 | 0.139790332 |
| after-final | casadi | 2 | 0.026891784 | 0.916680050 | 0.195737021 | 0.139212472 |
| after-final | casadi | 3 | 0.027456310 | 0.871252775 | 0.197799143 | 0.139381332 |
| after-final | numpy | 1 | 0.029918849 | 0.298250165 | 0.094350059 | 0.080895168 |
| after-final | numpy | 2 | 0.027130974 | 0.280613996 | 0.097478888 | 0.082490960 |
| after-final | numpy | 3 | 0.026811401 | 0.278624833 | 0.096499515 | 0.078893439 |

GTM 连续函数在初始点的冷/命中/load 值对拍及跨版本/后端值对拍通过（rtol=atol=1e-12；跨后端归一列向量/一维向量排列）。同一模型持久化 system_ir.json：705,211,756 → 2,639,046 字节；压缩计划 NumPy 72,920 → 57,954 字节、CasADi 67,126 → 58,364 字节，压缩前的 JSON 膨胀是更明显的成本。raw: build/oom-research/gtm-comparison/final-series.json、各目录 timing.json/values.npz；脚本 build/oom-research/gtm-compare.py，旧源码和 wheel 在 build/oom-research/pre-dag-*。此收益属于 FlyRuler 构建、分析与持久化链路，不包含 XLA 首次编译或 native CMake 编译。

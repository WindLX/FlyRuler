---
id: IM-316
kind: work
group: core
title: D 补齐C++flow与五入口执行契约
status: done
completion_note: 已交付 C++/PX4 共享包装的 flow、独立工作区和五入口版本化契约；同步补齐数值时长边界，移除重复 observe 元数据，保留固定 dt 的 discrete 语义。
completion_evidence: tests/core/test_cpp_model_contract.py 共8项实际 CMake 行为验收通过，覆盖 external_npz/embedded、PX4 宿主包装、RKMK/projected、Euler 单步非固定时长、空模型、大初值、原指针调用、零时长/非法时长/长度错误、跨实例并发及零新增分配；flow_only.cpp 以浮点异常探针验证不执行观测/effects/历史根。test_source_project.py、test_program_pipeline.py、codegen/test_project_export.py 回归通过；新增契约版本损坏恢复用例通过，搬迁后两个实际 smoke 构建通过。test_runtime_flow.py、test_native_flow.py、test_flow_bundles.py 回归通过，另对更新后的 eager/JIT/SX/MX 和 native batch 非法时长完成针对性验收。根 just check-packages、just check-docs 和 git diff --check 通过。未做 Windows、PX4 板级或 ROS2 容器验证，留给对应平台与 E。
parent: IM-312
depends_on:
- IM-315
---

## 目标

C++ continuous/discrete/constrain/observe/flow 与 Python 语义对齐。flow(t0,x,xd,u,p,duration_s,x_flow) 是所选积分法的一次变时长映射，不按 dt 分解 ticks；保持 xd/u/p，只返回 x。h=0 恒等，不求 RHS/约束。数值边界拒绝非有限/负时长；符号/JIT 路径明确域，不对符号做 Python 真值或静默转宿主。

## 接口与范围

项目 C 单元根加入既有 CasadiGraph.flow；按实际 CasADi 工作区生成 FLOW_ARG/RES/IW/W、资源参数与内存句柄生命周期。入口可用性由 emitter 能力决定，C++ 支持后不再全局禁用 source-project flow；不误报 PX4 能力。去重 observe 标志等重复真相，版本化契约。

## 验收

真实 C++/Python 比对零时长、非固定时长、非法时长、混合系统、资源与 SO3；验证 flow 不提交离散状态，不产生额外观察/effects；保留 discrete 固定 dt 行为；跨实例并发工作区独立。数值行为测试而非模板文本断言。

## 当前下一步

D 已完成，尚未提交；E（IM-317）依赖已就绪，等待用户启动。保留用户手写 ROS2 节点边界，不在本阶段改写节点或启动 Docker。

## 进展

2026-11-16：C 已提交 cd339d0；实际 CasADi flow 根加入源码单位，包装按 *_work 分配实例工作区并管理 checkout/release。入口可用性由实际图确定，PX4 共享包装也真实交付该入口。
2026-11-16：带长度和原指针 flow 均在执行前拒绝非有限或负时长；零时长在进入数值内核和浮点策略前直接复制 x。正常调用不求观测、效应或离散更新，不按 dt 拆 tick；显式时间、段末约束与所选 SO3 积分保持。
2026-11-16：execution.version=1；TargetProgram 格式提升为4、SourceProject 为2，旧目标/工程要求从当前模型程序重新生成；ModelProgram 格式4未变。移除重复 observe_available 保存字段，运行和生成能力读取 entries。用户、开发、生成工程 README/smoke 与生成 API 参考同步。

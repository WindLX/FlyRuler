---
id: IM-316
kind: work
group: core
title: D 补齐C++flow与五入口执行契约
status: todo
completion_note: ''
completion_evidence: ''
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

C（IM-315）已完成，依赖已就绪；等待下一轮启动，复用既有积分数学，不改积分公式。

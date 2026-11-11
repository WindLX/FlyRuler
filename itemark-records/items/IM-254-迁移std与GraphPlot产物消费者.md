---
id: IM-254
kind: work
group: workspace
title: 迁移std与GraphPlot产物消费者
status: done
completion_note: std/Graph/Plot真实消费者、typing/CLI及示例切换完成，删除旧Compiler依赖与假Backend。
completion_evidence: just _check-python-std与根check-packages通过；Env/Record/Plot/SS115项、Torch/物理15项、Graph20项通过；mainline三后端与Parquet回读通过。
parent: IM-246
depends_on:
- IM-252
---

## 目标

将std、Graph和Plot的实际受影响入口切换到新的编译/产物/运行interface，保持业务算法。

正式设计：docs/dev/components/core/16-model-artifact-export-design.md。

## 验收

- [x] Graph从明确产物路径只读运行，缺无关DLL/资产不妨碍拓扑，UI功能保持。
- [x] std的记录含义、时间戳、变量路径、数组形状和算法结果保持。
- [x] Plot既有records和呈现配置功能不因模型对象拆分回归。
- [x] 引用盘点覆盖源码、测试、typing、CLI和示例，无旧Compiler公共调用或转发。

## 阶段接口与责任

std runtime/analysis/env/records，Graph source/CLI，Plot模型描述与显式DSL导入；精确路径读取与最新缓存发现分开。依赖运行interface就绪，不人为等待工程导出。责任：本阶段实现者负责全部受影响调用与窄检查；已获用户实施授权；生产、消费者与验证由本轮指定owner分别负责。

## 下游迁移范围

std/Graph/Plot及其用户开发文档；不重写网页或新增工具链。

## 当前下一步

本项验收完成；后续实际回归由原owner修复，整体工作以IM-246及最终收口事项为准。

## 进展

已建立范围、依赖和验收契约，未开始实现。
- 2026-11-11：std_tools完成Graph真实验收：原18项通过，删除旧artifact-is-None断言后的单项通过；覆盖阻断NumPy/CasADi/_core后的纯读、依赖拓扑、HTTP、CLI signal退出与生命周期。std其余数值与类型检查继续进行。
- 2026-11-11：std_tools已交付全部owned迁移，无剩余阻塞：正式_check-python-std通过；Env/Recorder/Plot/SS115项、Torch/接地/求导15项、Graph20项行为分批通过；Graph保存/重开及mainline三后端轨迹/Parquet回读成功。mainline原numpy误走默认CasADi已修。最终状态待核心依赖收口后统一完成。

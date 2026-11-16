---
id: IM-314
kind: work
group: core
title: B 建立可保存恢复搬迁的SourceProject对象
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-312
depends_on:
- IM-313
---

## 目标

SourceProject(program, description, artifact) 成为正式只读对象。ProjectDescription 固定项目类型、名称、库目标、构建要求、资源/denormal 模式、实际执行与优化/生成来源；output_dir 和 build_hint 派生，不存重复路径，不混入导出机 ABI。

## 接口与范围

projects.export 返回正式对象；artifacts.save 接受 SourceProject；新增 artifacts.read_project，open.describe/read_program 共用模型闭包。artifacts/project.py、codec/publication、projects.py。相对路径、相对 README 构建命令、严格库存文件闭包；read 不执行生成或构建。
规范模型 JSON 以 settings 为唯一数值设置入口，迁移删除重复的顶层 dt/integrator/so3_integrator 投影，同步所有 reader/Graph/部署描述消费方，并版本化拒绝旧的不完整格式；不加入静默兼容解释。

## 验收

导出→保存→删除原缓存→搬迁→新进程 read_project/read_program→CMake 构建原源码成功；不加载原 provider 或重生成。settings/layout/initialization/analysis/execution/optimization 保持语义身份；仅保存库存源码和资源，不收集 build/install/log。版本或闭包损坏清晰报错，不静默 fallback。

## 当前下一步

前置 [[IM-313]] 已完成；下一步实现 artifacts/project.py 的正式工程对象，再贯通 save/read_project 和搬迁后原源码构建验收。当前尚未启动。

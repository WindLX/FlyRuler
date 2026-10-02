---
id: IM-12
kind: work
group: workspace
title: 准备发行元数据与五平台构建验收CI
status: done
completion_note: 自有发行代码MIT署名2026 windlx、第三方法律文件及五平台原生构建验收CI交付；仅Linux x64完成实际验收，其余四个平台明确尚未实测。
completion_evidence: packages/fly_ruler/LICENSE、pyproject.toml；scripts/collect_tool_licenses.py、collect_rust_licenses.py；.github/workflows/build-wheels.yml通过actionlint；17项工具/许可测试通过；最终Linux本地wheel证据见IM-10。
depends_on:
- IM-10
---

## 目标

补齐自有发行代码 MIT 许可（2026 windlx）、第三方许可及发行元数据；准备 Linux x64/arm64、macOS x64/arm64、Windows x64 原生构建验收 CI。

## 验收

Linux x64本地实测；其余平台CI配置与脚本交付并标明未实测。Linux基线manylinux_2_28，macOS deployment target15.0。CI只构建验收保存产物，不上传、不推送、不配置发布账号。

## 当前下一步

由 [[IM-61]] 接续其他四平台真实CI，由 [[IM-61]] 接续正式发布授权与名称核实；当前工作流只构建验收保存产物。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：发行自有代码MIT（2026 windlx）及metadata已补齐；五平台固定runner CI只构建验收保存产物，actionlint通过。其他平台尚未实际运行，本轮不上传或推送。
- 2026-10-01：Linux实际交付完成；其余四平台未实测与正式发布后置分别由IM-26/IM-27保留，未运行托管CI、未上传、未推送。

## 历史进展

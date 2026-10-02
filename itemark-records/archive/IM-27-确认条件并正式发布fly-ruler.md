---
id: IM-27
kind: work
group: workspace
title: 确认条件并正式发布fly-ruler
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-1
depends_on:
- IM-12
merged_into: IM-61
---

## 目标

在实际发布另获明确授权后，核实 fly-ruler 名称和发布账号条件，配置正式发行流程并上传经过验收的产物。

## 验收

发布授权、名称和许可条件明确；发行范围与已实测平台一致；真实上传和新环境安装可核。本地构建或工作流配置不能作为已经发布的证据。

## 当前下一步

等待用户决定实际发布与账号接入。当前发行范围按IM-55改为Python-only core/std wheel（2,524,290字节），Graph/Plot独立工具；最终Linux六环境与glibc2.28验收通过，普通push/PR校验和v版本tag验收后发布CI已准备。实际tag推送、PyPI/TestPyPI/GitHub Release上传均未由本轮执行；其他四平台实际运行由IM-26接续，不再沿用旧98MB四件套作为当前候选。

## 进展

2026-10-01：发行元数据、MIT 与第三方声明及 Linux wheel 已准备，实际发布后置。

## 历史进展

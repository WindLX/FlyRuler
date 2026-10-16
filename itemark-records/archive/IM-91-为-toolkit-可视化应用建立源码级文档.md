---
id: IM-91
kind: work
group: docs
title: 为 toolkit 可视化应用建立源码级文档
status: done
completion_note: 在 toolkit/fly-ruler-viz 内新增源码级 DOCUMENTATION.md 并在根仓库 toolkit/README.md 建立入口：逐文件说明 core 应用 features、proto 接入层、demo、测试、配置与资产链路的模块职责、公开函数与信号签名、参数与返回值语义与调用关系，并附待核事项与中文注释缺口清单。
completion_evidence: toolkit/fly-ruler-viz 提交 89cc64b（DOCUMENTATION.md 1713 行，逐条结论以 仓库根相对路径:行 标注）；根仓库 toolkit/README.md 指向该文件；缺口统计：features/** 227 条、tools/** 与 examples/** 31 条、tests/** 与 addons/fly_ruler_proto/** 0 条，合计 258 条公开函数与信号缺少紧邻中文注释（addons/phantom_camera 为 vendored 第三方代码，不计入）。
---

## 目标

为 toolkit/fly-ruler-viz 的 core 应用、proto 接入层、demo 与工具链建立可复核的源码级文档，并在仓库根提供文档入口；同时盘点公开函数与信号的中文注释覆盖情况。

## 验收

- 文档覆盖 features/**、addons/**、tests/**、examples/**、tools/**、scenes、aircraft/profiles 与 project.godot，逐条结论可 grep 复核。
- 仓库根 toolkit/README.md 提供可达入口。
- 公开函数与信号的中文注释缺口有准确统计与逐条位置。

## 当前下一步

中文注释缺口 258 条（features/** 227 条、tools/** 与 examples/** 31 条）尚未补写，需确认是否在 toolkit 子仓内逐函数补中文注释。

## 进展

2026-10-03 文档完成：DOCUMENTATION.md 落盘并提交为 89cc64b，根入口 toolkit/README.md 已建立。中文注释缺口清单见文档第 20 章。

## 历史进展

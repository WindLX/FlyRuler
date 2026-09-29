---
id: IM-100
kind: work
group: proto
title: 清理 proto core/README.md 末尾孤悬的英文段落
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

`packages/fly_ruler_proto/core/README.md` 在「## 10. 相关文档」之后残留一段孤悬英文（第 781-783 行），内容与 `arch.md` 已承载的控制平面分层说明重复，疑似误粘贴。删除该段，使 README 以相关文档列表收尾。

## 验收

- `packages/fly_ruler_proto/core/README.md` 不再存在第 781-783 行那段英文。
- 文件以「## 10. 相关文档」的链接列表结尾。
- proto 子仓的既有检查与测试保持通过。

## 当前下一步

删除 `packages/fly_ruler_proto/core/README.md:781-783`。

---
id: IM-5
kind: work
group: proto
title: 收敛proto与PX4 SDK基线
status: done
completion_note: 协议与 PX4 Rust 迁移基线、版本对齐和 cursor ACK 回归已验证并本地提交。
completion_evidence: 两仓 check-rust/check-python/test-rust/test-python 通过；无硬件测试通过，真实 HITL 与 Windows 未运行。
parent: IM-2
---

## 目标

审阅cursor协议/绑定和PX4 Rust迁移，核实Python与Rust依赖版本一致，完成无硬件回归。

## 验收

公开协议/生命周期测试与类型检查实际通过；SDK版本一致；真实HITL/MSFS等环境验证单独报告。

## 当前下一步

保留独立 SDK 环境，文档重写时说明未自动重连和人工 heartbeat 边界。

## 进展

2026-10-01：按用户确认的实施方案建立事项；尚未完成验收。
- 2026-10-01：proto cursor ACK 跳序缺陷已修复并有回归；PX4 Python 依赖同步 proto 0.4。两仓 Rust/Python 检查测试通过；真实 HITL、MSFS Windows 未运行。

## 历史进展

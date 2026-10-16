---
id: IM-224
kind: work
group: core
title: 修复 Windows off 模型退出时的临时 DLL 清理告警
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

修复 Windows cache_policy="off" native 模型退出时的临时 DLL 目录清理告警。保持模型计算、资源生命周期和默认持久缓存契约，不强制卸载仍被 CPython/pybind11 引用的扩展，不吞删除错误。本项是发行验收发现的独立非致命问题，不在 v0.1.4 中临时引入 DLL 卸载或进程清理平台。

## 验收

1. 在真实 Windows 进程中构建并执行 off 模型，正常退出后不出现 TemporaryDirectory/WinError5 traceback；清楚定义安全的临时文件回收时点与剩余文件。
2. scalar/batch、多实例、异常退出及资源两模式的计算与所有权保持；默认 reuse/readonly 不新增前置条件。
3. 回归使用子进程检查退出 stderr 和目录状态，不使用不安全 FreeLibrary、不隐藏 PermissionError、不靠缩短目录规避已加载 DLL 的锁。

## 当前下一步

由 core 所有者先核对 CPython 扩展引用、_NativeBuild owner 和 Windows 文件共享生命周期，再选择安全回收方式；当前未实施。

## 进展

- 2026-10-16：IM-222 最终 Windows wheel 全功能隔离验收通过，但子进程退出时临时 .pyd 仍被映射，weakref/TemporaryDirectory 清理输出 PermissionError WinError5。默认持久缓存不走该删除路径，模型计算和 bundle 新进程恢复通过。证据为 packages/fly_ruler/build/release-v014/evidence/windows/evidence.json 及仓库外 Windows VM exchange/release014-windows-verified.log；本项与 LongPathsEnabled/LoadLibraryEx 长路径修复不同。

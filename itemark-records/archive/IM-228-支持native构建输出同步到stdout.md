---
id: IM-228
kind: work
group: core
title: 支持native构建输出同步到stdout
status: done
completion_note: 已添加NativeBuildOptions.stream_output，按用户要求默认True；configure/build合并输出逐行转发到stdout并完整写日志，可显式False关闭stdout转发。兼容debug且不重复转发，不影响缓存身份；文档/API/示例已同步。
completion_evidence: 真实CMake及builder回归22项通过，native实编与target回归16项通过，示例58通过3项显式环境跳过；根check-packages/check-models/check-toolkit/check-docs全部通过（含API漂移）。日志在build/im228-native-stream-output/。
---

## 目标

通过NativeBuildOptions.stream_output控制CMake configure/build合并输出同步到stdout，同时保留完整日志。按用户明确要求默认True，可显式False关闭stdout转发；兼容原有debug终端输出，verbose仅控制命令详细程度，输出选项不改变native缓存身份。同步测试、示例与用户/开发/API文档。

## 验收

真实CMake验证stdout/stderr合并、默认stdout、显式关闭、quiet下显式stdout、debug不重复转发以及configure/build失败时日志与错误可见性；确认scalar/batch共用设置、缓存身份不变，公开示例和API同步。

## 当前下一步

本轮完成；用户可直接使用默认stdout转发，需仅保留日志时设置stream_output=False。

## 进展

用户将默认值确定为True。实现复用原debug逐行日志路径；原仅日志mock测试显式使用stream_output=False，新增真实CMake stdout/stderr、quiet/debug、开关与configure/build失败回归；缓存身份测试覆盖开关变化。22项builder、16项native/target、58项示例及四组根检查通过。

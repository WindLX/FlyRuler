---
id: IM-180
kind: work
group: core
title: 接入native构建选项并提交编译加速改动
status: done
completion_note: 'NativeBuildOptions及缓存身份、指南/API和教学例子全部实现并验收；与IM-178/179编译加速一起按用户授权提交main，提交标题为feat(core): 接入 native 构建选项并优化编译速度。无推送。'
completion_evidence: packages/fly_ruler/python/fly_ruler_core/targets.py; packages/fly_ruler/python/fly_ruler_core/codegen/casadi/builder.py; packages/fly_ruler/tests/core/codegen/test_builder.py; packages/fly_ruler/tests/core/codegen/test_native_codegen.py; packages/fly_ruler/examples/core/native.py; docs/guide/components/core/05-codegen.md; build/native-build-options/*log
---

## 目标

接入标量/批量共用NativeBuildOptions，支持parallel_jobs、generator、verbose与cmake_defines，补齐C/C++及flags/toolchain等构建输入缓存身份。用户授权在main提交本轮及既有编译加速改动，排除ROS2等无关改动。

## 验收

默认调用保持可用；真实native与batch构建验证编译器/flags/LTO/日志透传、并发变化命中缓存、编译设置变化失效、环境flags与toolchain文件变化失效。公共API/指南同步，窄回归与工作区门禁通过后定点提交。

## 当前下一步

实现和验收完成，定点提交到main；保留ROS2等无关修改，不推送。后续可通过build.parallel_jobs和cmake_defines实验并发、编译等级和LTO取舍。

## 进展

NativeBuildOptions接入parallel_jobs/generator/verbose/cmake_defines，scalar/batch共用。缓存键记录一次工具链输入并用于manifest，含C/C++、环境flags、CMake变量和toolchain内容，调度/日志选项不进入键。23项窄回归通过，含Linux真实scalar/batch的O1、LTO关闭、MODULE链接flags、数值一致、并发变化命中与flags变化失效；模拟Windows Ninja无-A。首次测试误用SHARED链接flags而失败，改用MODULE变量后通过；正式指南已同步。
提交前根四项静态检查通过，Rust218通过；Python全量1240通过/4skip/2subtests，唯一失败为新公开API未登记示例目录。补齐NativeBuildOptions及两target.build的catalog，更新native教学示例共用两任务/LTO关闭设置，catalog3项复核通过；实现与数值回归未改，不重复已通过的全量测试。根模型/文档/示例等剩余门禁续跑。Graph浏览器门禁因Playwright所需1248不存在失败，使用现有1228浏览器及项目已支持的PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH重跑，无前端修改或浏览器下载。
目录修复后core strict/ruff再检查通过，示例50通过/3显式环境跳过；根test-docs通过（19工具单测、图示、20脚本），test-toolkit使用现有浏览器复核通过，test-ci8通过，RL28通过。正在收尾203项四模型回归，并显式启用native教学例子验证本轮新增用法。
最终四模型203通过，显式native教学例子所在测试文件10通过/2跨工程跳过；其余通过项：四项静态check及check-ci，Rust218，Python全量1240通过/1catalog失败/4skip/2subtests后补目录且3项窄复核通过，示例50/3skip，RL28，Graph50服务端/8浏览器，Plot39前端/49服务端/1Python，安装器31，CI8，docs19工具单测/图示/20脚本。全量pre-commit曾因两页格式及catalog失败退出，均修复并用对应分组续跑，未将失败的整条命令记为通过。未运行SDK/Godot/HITL/跨平台native。

## 历史进展

---
id: IM-188
kind: work
group: workspace
title: 提交除FLEXOP外的工作区与ROS2实验快照
status: done
completion_note: 非FLEXOP工作区快照已按所属Git仓库提交，保留FLEXOP模型、文档、术语与事项未提交；发行v0.1.2保持38f41a9。
completion_evidence: ROS2提交b423b22；主仓工作区快照提交；build/publish-v012/ros2-check-test.log（check通过及12项project/native回归）；build/publish-v012/workspace-resume-check.log；git status。
---

## 目标

按用户授权提交所有非FLEXOP工作区改动，先提交实际所属子模块，再提交主仓引用；保留FLEXOP目录与其事项记录未提交，发行v0.1.2标签不变。

## 验收

非FLEXOP代码、配置、文档与事项均落入所属Git提交；无凭据、个人路径或构建产物入库；工作区仅保留FLEXOP相关未提交内容；ROS2/Studio不发行。

## 当前下一步

本地提交完成，不推送这些新工作区提交，不移动已发行v0.1.2；继续原Linux/Windows手动发行。FLEXOP目录及其文档、术语、事项仍处于用户开发状态。

## 进展

ROS2静态检查发现9处测试调用仍把output_dir/package_name作为位置参数，与现有keyword-only接口不符；已仅修正测试调用，不修改业务实现。子仓just check通过，12项project/native真实构建回归通过。根检查首次受缺失scipy-stubs阻塞，已恢复开发依赖并续跑剩余检查。提交前清除IM-133中个人绝对路径，归档定位保留为CODEX_HOME相对入口。FLEXOP新产生的文档、术语、事项与混合导航hunk同样排除。
ROS2最终提交b423b22；根check-packages在首轮通过，其余check-models/check-toolkit/check-docs/check-ci恢复环境后续跑通过，CI范围8项通过。子仓新增文件的尾空白已清除。只保存实验源码与契约，不发行ROS2/Studio。

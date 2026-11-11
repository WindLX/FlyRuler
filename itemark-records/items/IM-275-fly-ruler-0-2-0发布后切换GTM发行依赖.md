---
id: IM-275
kind: work
group: gtm
title: fly-ruler 0.2.0发布后切换GTM发行依赖
status: todo
completion_note: ''
completion_evidence: ''
---

## 目标

fly-ruler 0.2.0正式发布可安装后，将fr_gtm切换到公开发行依赖并完成独立环境验收。

## 验收

- 在GTM所属仓将fly-ruler最低依赖更新为0.2.0，刷新独立uv.lock，并确认本次从公开索引安装0.2.0；不使用父仓源码或本地源覆盖。
- 完成GTM独立环境检查、数值和冻结参考验收，提交依赖、锁文件以及README/AGENTS的依赖事实。
- 主仓更新GTM gitlink与安装页的源码候选说明；不把发布前候选安装当作公开版本安装证据。

## 当前下一步

等待fly-ruler 0.2.0正式发布。发布后在GTM仓更新依赖及锁文件，执行独立pre-commit并提交。

## 进展

用户要求在0.2.0发布后切换；当前GTM阶段接口迁移已提交32ba4b4。发布前保留现行依赖声明和锁文件。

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

- 在GTM所属仓更新fly-ruler最低依赖为0.2.0并刷新独立uv.lock，不使用父仓源码或临时本地源覆盖。
- 用公开索引解析到的0.2.0运行GTM检查与数值/冻结参考验收，提交依赖、锁文件和对应安装说明。
- 主仓更新GTM gitlink；不把候选源码安装当成公开版本安装证据。

## 当前下一步

等待fly-ruler 0.2.0正式发布。发布后在GTM仓更新依赖及锁文件，执行独立pre-commit并提交。

## 进展

用户要求在0.2.0发布后切换；当前GTM阶段接口迁移已提交32ba4b4。发布前保留现行依赖声明和锁文件。

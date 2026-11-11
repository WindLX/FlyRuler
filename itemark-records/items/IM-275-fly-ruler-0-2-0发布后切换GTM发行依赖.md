---
id: IM-275
kind: work
group: gtm
title: fly-ruler 0.2.0发布后切换GTM发行依赖
status: done
completion_note: GTM基础与JAX/CUDA extras最低依赖切换至公开fly-ruler>=0.2.0，独立uv.lock固定0.2.0，日常独立环境已从PyPI同步；182项pre-commit及安装包十步仿真通过。提交dd99f02已推送，README和AGENTS依赖事实已同步。
completion_evidence: https://github.com/WindLX/fr_gtm/commit/dd99f02；models/fr_gtm/pyproject.toml、uv.lock、README.md、AGENTS.md；results/release-0.2.0/gtm-lock.log、gtm-public-sync.log、gtm-public-precommit.log（182 passed）、gtm-installed-public.log（公开SDK+已安装GTM wheel，10步仿真）、gtm-public-push.log；主站安装说明和gitlink随本次收尾提交更新。
---

## 目标

fly-ruler 0.2.0正式发布可安装后，将fr_gtm切换到公开发行依赖并完成独立环境验收。

## 验收

- 在GTM所属仓将fly-ruler最低依赖更新为0.2.0，刷新独立uv.lock，并确认本次从公开索引安装0.2.0；不使用父仓源码或本地源覆盖。
- 完成GTM独立环境检查、数值和冻结参考验收，提交依赖、锁文件以及README/AGENTS的依赖事实。
- 主仓更新GTM gitlink与安装页的源码候选说明；不把发布前候选安装当作公开版本安装证据。

## 当前下一步

公开发行依赖切换完成；GTM正常开发从本仓PyPI依赖和独立锁文件继续，不再使用临时候选SDK。

## 进展

用户要求在0.2.0发布后切换；当前GTM阶段接口迁移已提交32ba4b4。发布前保留现行依赖声明和锁文件。

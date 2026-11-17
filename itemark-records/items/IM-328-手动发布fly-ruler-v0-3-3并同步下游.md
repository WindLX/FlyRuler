---
id: IM-328
kind: work
group: workspace
title: 手动发布fly-ruler-v0.3.3并同步下游
status: done
completion_note: v0.3.3 已手动发布 GitHub/PyPI，Linux/Windows wheel 与 sdist 验收通过；完整本地 pre-commit 通过；五个模型和 ROS2 的依赖同步，独立下游锁/环境验收通过，ROS2按要求不提交。
completion_evidence: https://github.com/WindLX/FlyRuler/releases/tag/v0.3.3；https://pypi.org/project/fly-ruler/0.3.3/；tag 256e00b；/tmp/fr-release-033/pre-commit.log；linux-final-acceptance/evidence.json；sdist-acceptance.log；windows-pe.log；pypi-final-acceptance.log；gtm-test.log；flexop-test.log；ros2-check-tests.log；ros2-colcon.log
---

## 目标

完成 v0.3.3 文档及依赖同步、提交、完整本地 pre-commit 和 Linux/Windows wheel 与 sdist 手动 GitHub/PyPI 发布。不触发 Actions，Windows 仅交叉构建与包验收，ROS2 不提交。

## 验收

IM-327 与配套用户/开发/API 文档进入发布提交；根 pre-commit 通过；最终 Linux wheel 隔离安装及运行验收、manylinux 2.28 检查、Windows PE/归档检查和 sdist 验收通过；GitHub/PyPI 0.3.3 可下载；所有直接依赖 fly-ruler 的模型/ROS2 下限或固定版本及独立锁文件升级；发布后 PyPI 独立安装和 fr-docs 启动成功。

## 当前下一步

发布与下游同步完成；ROS2本地修改继续由用户开发，后续可回到ModelNode生命周期和通信设计。

## 进展

- 2026-11-17：统一版本已通过 just set-version 更新到 0.3.3；完整根 pre-commit 正在运行。Linux manylinux 2.28、Windows x64 wheel 和 sdist 已手动构建，包库存、PE 和 GLIBC<=2.28 检查通过，正在做独立安装/运行及 sdist 重建验收。三个网页均重新构建并收录；下游正式声明已更新，独立锁文件待 PyPI 发布后解析。
- 2026-11-17：最终 Linux wheel 独立安装（NumPy/CasADi/JAX、native/native_batch、C++ smoke、保存搬迁、Recorder/Loader、Graph/Plot/fr-docs）通过；sdist 独立重建安装及相同实际行为验收通过。修正发行验收程序显式传入资源包路径（产品 wheel 无改动）；Windows 为 PE/库存检查，未执行宿主或 VM。报告 /tmp/fr-release-033/linux-final-acceptance、sdist-acceptance.log、windows-pe.log、sdist-inventory.json。
- 2026-11-17：完整根 just pre-commit 已通过（退出 0）：Rust 233 项、core/std/docs 2434 项、发行工具/教学示例、三个共享模型、Graph/Plot 单测与浏览器行为、文档链接/API/图示及 32 个实际教学脚本。最终 wheel/sdist 验收及 twine check 通过。先提交并推送 SDK 发布源码，再上传 PyPI；PyPI 可用后更新独立下游锁文件与环境并提交 gitlink，最后为完整工作区打 tag、手动 GitHub Release。
- 2026-11-17：SDK 源码提交 5e978e4 已推送，PyPI 0.3.3 三份文件上传成功。GTM/FLEXOP 独立锁已解析官方 0.3.3，正在本地环境验收；ROS2 的首次解析拿到发布前缓存，改用无缓存的官方索引刷新，不修改 Python 支持范围。PyPI 隔离验收首次缺少 venv/bin PATH，已按 CLI 实际执行要求补齐 PATH 重跑。
- 2026-11-17：发布后 PyPI 独立环境安装和十步/Graph/Plot/fr-docs CLI+服务验收通过；GTM check/23项后端行为、FLEXOP check/10项Actuator与LPV JVP行为通过并各自提交推送（GTM见日志，FLEXOP 6beaced）。ROS2解析根因已定位：全局高优先级 TUNA 索引遮蔽官方 PyPI，而 --index-url 只改默认索引；改用 --index 将官方 PyPI 放在首位，不改 Python 支持范围。
- 2026-11-17：下游同步完成：quad/F16/eVTOL 约束与根锁为0.3.3；GTM独立提交55f6c87、FLEXOP独立提交6beaced已推送，均使用官方 PyPI 0.3.3 并通过检查/数值验收。ROS2 官方索引锁/日常环境升级，check及16项project行为通过，保持不提交。下一步为完整工作区打v0.3.3标签并上传GitHub的三份已验收产物。
- 2026-11-17：GitHub v0.3.3 已正式发布，3份附件 uploaded，非 draft/prerelease；PyPI 0.3.3 同批 wheel/sdist 可安装。tag=256e00b，源码发布提交5e978e4；主仓/两个独立下游均已提交推送。ROS2仍未提交，但其正式环境、锁文件与重新生成的学习native已为官方0.3.3，colcon成功。完整证据目录 /tmp/fr-release-033；本轮无 Actions 作业。

---
id: IM-227
kind: work
group: workspace
title: 本地验收并发布fly-ruler-v0.1.5-Linux和Windows
status: done
completion_note: 完成完整根级pre-commit、Linux manylinux2.28与Windows最终产物验收；提交6d6909e并推送main与v0.1.5标签，PyPI发布3项Python产物，GitHub正式Release发布7项资产。公开PyPI干净安装、十步仿真与Recorder→Loader回读通过。仅支持schema6/layout2，排除项未发布。
completion_evidence: https://pypi.org/project/fly-ruler/0.1.5/；https://github.com/WindLX/FlyRuler/releases/tag/v0.1.5；packages/fly_ruler/build/release-v015/evidence/pre-commit.log；packages/fly_ruler/build/release-v015/evidence/github-release.json；packages/fly_ruler/build/release-v015/evidence/pypi-install/；packages/fly_ruler/build/release-v015/evidence/windows-long-paths-publish/report.json
---

## 目标

发布 fly-ruler v0.1.5，包含 IM-223 subnormal 策略与 IM-225 Windows 长路径/v2缓存/单次发布改动。先执行完整根级 pre-commit，再由统一版本入口更新版本、验证最终产物、提交全部上游修改、打tag并发布。沿用无Actions额度时本地门禁发布，仅Linux x86_64和Windows x86_64的Python包及Graph/Plot；不发布ROS2、Studio、两个用户安装脚本或fr_flexop。禁止使用subagent。

## 验收

- 完整根级just pre-commit通过，版本通过just set-version 0.1.5统一更新及check-versions核对。
- Linux manylinux2.28与Windows x86_64最终wheel隔离安装验收，sdist清单正确；Windows最终包验证长路径、独立进程缓存与搬迁。
- Linux/Windows Graph和Plot归档只含程序及LICENSE，Windows交叉编译工具在实际Windows启动验收；最终GitHub资产正好7项。
- 主仓提交全部授权范围改动，推送精确main和v0.1.5标签；PyPI和GitHub Release发布成功并从PyPI新环境安装核对。
只支持manifest schema6/layout_version2；旧缓存及旧归档拒绝，CasADi单入口恢复fallback删除，Graph同步只读当前版本；新归档搬迁继续验收。

## 当前下一步

已发布v0.1.5，可安装fly-ruler==0.1.5或下载Linux/Windows的Graph/Plot独立程序。旧缓存及旧归档须从模型声明重新编译。

## 进展

- 发布前工作区包含IM-225修改；IM-223已提交为ee5808d。现有版本为0.1.4，未找到0.1.5既有发布事项或GitHub Release。
- 2026-10-16：根级pre-commit已完成静态阶段与Rust231项测试，正在执行core/std/release全量回归；Windows现有VM已启动，Rust1.97.1的MSVC目标与现有SDK/python3.lib就绪。计划Linux manylinux2.28、Windows交叉编译并对最终包做真实Windows验收；PyPI0.1.5与GitHub v0.1.5当前均不存在，仓库保持PRIVATE。
- 2026-10-16：首轮完整门禁定位到v2派生目标跨缓存根引用旧program的问题（4项native转换失败）；另9项发行契约失败来自执行过程中统一版本切换，已固定0.1.5重跑。新增双来源转换与工程导出回归，修正派生目标沿用来源模型分组，不清理或掩盖损坏缓存。首版两平台最终wheel及Windows策略关闭下12项长路径验收均通过；该定位修复后将重建最终包并重跑验收。
- 2026-10-16：用户新增要求：删除旧布局兼容，只支持当前布局。本次发行改为manifest schema6/layout_version2，拒绝旧缓存与旧归档，删除单入口CasADi恢复fallback；Graph同步。已有候选包验收不再代表最终版本，将在该契约下重建、重新验收两平台并跑完整门禁。
- 2026-10-16：仅新布局最终候选验收已完成：Linux/Windows wheel与当前schema6/layout2实现一致，Linux release profile、GLIBC<=2.28、sdist与Twine严格检查通过，glibc2.28容器实跑主线10步；Windows CPython3.13最终wheel隔离安装及LongPathsEnabled=0的12项MSVC长路径/缓存/搬迁检查通过并恢复策略。两平台Graph/Plot独立归档已启动服务，读取新布局拓扑与Parquet数据通过。完整pre-commit数值阶段仍在运行，尚未打tag或上传。
- 2026-10-16：Windows最终wheel另实跑subnormal教学模型：native与native_batch各inherit/flush_to_zero共4项构建、保存恢复通过；极端缩放inherit约0.01、flush为0，普通值仍为4。真实Windows策略已恢复LongPathsEnabled=1，所有发行VM验收完成。
- 2026-10-16：当前实现的根级门禁已完成core/std/release：1727通过、51按环境跳过、2 subtests通过；Rust231通过，示例58通过/3显式环境跳过。其余RL/四模型、工具与文档分组继续执行。
- 2026-10-16：完整根级just pre-commit通过（exit0）：Rust231；core/std/release1727通过/51跳过；示例58通过/3显式目标跳过；RL、四模型、Graph/Plot含浏览器与独立二进制、文档与28个示例脚本、CI脚本9项均完成。最终两平台wheel、manylinux2.28实跑、sdist、工具包与Windows12项长路径及4项subnormal验收已通过，7项资产清单核对完成。发布提交和上传尚未执行。日志：packages/fly_ruler/build/release-v015/evidence/pre-commit.log。
- 2026-10-16：正式发布完成：发行tag v0.1.5指向6d6909e，main与tag已推送；PyPI的2个wheel及sdist公开可用，GitHub正式非draft/non-prerelease的7项资产名称和长度与候选清单一致，仓库维持PRIVATE。公开PyPI首次安装遇到索引更新延迟，确认simple索引与版本JSON可见后定向刷新fly-ruler元数据，干净CPython3.12安装成功；导入全部来自新venv，主线10步、Recorder→Loader与30个模板核对通过。发行范围未包含ROS2/Studio/两个用户安装脚本/fr_flexop；Windows VM验收后已恢复策略并停止，存储保留。

## 历史进展

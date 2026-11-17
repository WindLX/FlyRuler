---
id: IM-244
kind: work
group: workspace
title: 发布0.1.7并将GTM迁至独立Git仓
status: done
completion_note: fly-ruler0.1.7已手动发布到PyPI和GitHub，GTM保留历史独立并作为主仓子模块；门禁、公开包安装及干净克隆验收完成。Windows按用户批准只做交叉构建/包库存检查。
completion_evidence: https://pypi.org/project/fly-ruler/0.1.7/；https://github.com/WindLX/FlyRuler/releases/tag/v0.1.7；https://github.com/WindLX/fr_gtm/commit/dcc71f4246544949ed6368ca56116be403ecb4c7；主仓cf86dc0已推送；results/release-0.1.7下pre-commit.log、pre-commit-resume.log、manylinux-wheel/evidence.json、public-acceptance.log、docs-submodule.log、submodule-clone.log；GTM公开包门禁/tmp/gtm-public-precommit.log为172passed/7skipped，离线及无硬件示例、构建均成功。
---

## 目标

同步当前units/坐标/GTM文档并执行pre-commit与提交；手动发布fly-ruler 0.1.7的Linux x86_64 manylinux2.28、Windows x86_64 wheel及sdist到PyPI与GitHub；保留历史将GTM拆到git@github.com:WindLX/fr_gtm.git，以子模块保持原路径，依赖已发布0.1.7。

## 验收

根与GTM适用pre-commit通过；版本脚本同步全部来源；最终产物库存、Linux发行验收、Windows既定交叉构建范围清楚；PyPI及GitHub三个资产与干净安装验证成功。GTM远程已有完整有效源码/历史、独立锁文件/环境、发布依赖及可用文档；主仓gitlink和clone/文档CI衔接完成，ROS2现有改动保留。

## 当前下一步

已交付；主仓更新后运行git submodule update --init models/fr_gtm packages/fly_ruler_proto packages/fly_stick。GTM开发进入其目录运行just setup/check/test，后续修改在独立仓提交。

## 决策

用户明确选择沿用0.1.6的两平台手动发布，不触发Actions自动发行；GTM远程为空且公开。现有源码在main，迁移以保留历史的subtree split为基础，最终主仓保留models/fr_gtm子模块以维持路径入口。
用户确认GTM保留子模块以支持主站文档引用；保留其新增/models/fr_gtm/忽略规则，最终仅显式跟踪gitlink，不追踪独立工作区散文件。Windows宿主验收例外已明确确认。

## 进展

版本入口已同步0.1.7；GTM pre-commit、离线示例及无硬件dry-run通过。Linux manylinux2.28 wheel完整release profile与GLIBC符号/动态依赖检查通过，Windows交叉构建与库存检查、sdist与Twine三文件检查通过。用户明确允许本轮Windows不做宿主验收并要求标注。主仓完整pre-commit仍在运行。
发布平台与Windows例外均已获明确确认。版本检查三包通过；GTM所有测试、当前油门噪声与冻结标定独立测试、离线示例及无设备dry-run通过。GTM章节正文已移至models/fr_gtm/docs，主站保留include壳页，链接/正文/格式门禁已衔接并验证。发行三个文件与完整Linux隔离验收就绪，等待根pre-commit完成后提交和公开发布。
- 2026-11-07：已推送发行提交9959c4e及v0.1.7，PyPI和GitHub Release三个文件均公开可见。公开PyPI干净环境验收10步、Recorder/Loader、30模板、Graph网页/CLI及Plot网页/二进制数据通过。Windows仅交叉构建/库存验收，Release已标注。GTM已保留历史拆分，改为公开0.1.7依赖，独立环境正在回归。
GTM基于原目录历史拆分31个提交，独立提交dcc71f4已推送到指定SSH远程；固定公开fly-ruler==0.1.7并移除所有本地依赖映射。公开包环境pre-commit 172 passed/7 skipped，离线示例、无硬件stick示例、wheel/sdist构建及气动资源/版本依赖库存检查通过。旧.git/modules/models/fr_gtm残留指向已不存在的2026-10-01备份路径，保留迁至.git/retired-submodules/fr_gtm-pre-v017后正常absorbgitdirs；现有.venv/build/results未移动。
主仓cf86dc0已推送，独立远程GTM干净克隆后uv sync --locked与100步仿真记录成功；主仓新克隆可从远程检出GTM/proto/stick三个gitlink，9个GTM章节include源全部存在。文档最终check、格式及CI范围13项测试通过；原有ROS2未提交内容保留。

## 协调

检测到用户并行新增根.gitignore的/models/fr_gtm/忽略条目（15:48），已询问最终是保留submodule还是完全移出主仓；未覆盖该条目，GTM Git迁移等待此边界确认，fly-ruler回归继续。

## 发行门禁

- 2026-11-07：根pre-commit全部静态门禁、Rust231与SDK2421通过；末尾文档测试旧blocks路径修正后，既有入口补跑docs runtime及CI全部通过（30示例0失败、23文档测试、12 CI测试）。GTM pre-commit与离线/无硬件示例通过。进入提交与公开手动发布。

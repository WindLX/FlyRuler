---
id: IM-241
kind: work
group: workspace
title: 本地发布fly-ruler 0.1.6 Linux和Windows
status: done
completion_note: 完成0.1.6版本/发行说明提交与main/v0.1.6推送，本地手动发布Linux x86_64 manylinux2.28、Windows x86_64 wheel和sdist三项到PyPI及GitHub正式Release，未触发Actions。Linux完整release profile与glibc2.28容器实跑通过；Windows按用户明确指示不做宿主验收，VM/下载已停止。公开PyPI全新环境安装、十步仿真/Record回读及Graph/Plot网页/二进制API通过。
completion_evidence: https://pypi.org/project/fly-ruler/0.1.6/；https://github.com/WindLX/FlyRuler/releases/tag/v0.1.6；发行tag指向2c15bab；版本提交d4e0aa6、VM快照修复0ac713d；results/release-0.1.6/{pre-commit,manual-ci,manylinux-build,manylinux-verify,manylinux-container,windows-build,twine-check,pypi-upload,pypi-install}.log；manylinux-wheel/evidence.json；manylinux-baseline/evidence.json；pypi-release.json；github-release.json；pypi-imports.json；actions-state.json
---

## 目标

按用户授权提交并推送0.1.6版本/发行说明，因Actions额度不足改用本地门禁正式发布，仅Linux x86_64、Windows x86_64 wheel及sdist；不发布macOS/arm64或独立Graph/Plot工具。保留ROS2现有修改，不使用subagent。

## 验收

复用IM-240完整pre-commit与版本检查；Linux最终manylinux2.28 wheel完成隔离和基线验收；Windows最终wheel交叉构建及已完成库存/Twine检查保留，按用户后续明确指示不执行Windows验收。提交main与v0.1.6精确推送且不触发Actions；PyPI/GitHub Release各只有Linux/Windows wheel和sdist三项，公开PyPI干净安装核对。

## 当前下一步

0.1.6已正式发布，可使用uv pip install fly-ruler==0.1.6。Linux/Windows x86_64 wheel与sdist已公开，macOS/arm64未发布；Windows本次不做宿主验收。发布证据保留在results/release-0.1.6，专用VM已停止，ROS2用户修改保留。

## 进展

- 2026-11-02：0.1.6版本/发行说明以d4e0aa6提交并推送main，v0.1.6标签已加入Actions排除，提交带skip-ci且查询无新工作流。修复Windows VM源码快照缺build_backend.py（窄测试4项通过）以0ac713d推送。Linux manylinux2.28和Windows x86_64最终wheel已构建；Linux release profile完整验收和GLIBC<=2.28检查通过。旧Windows专用VM存储缺失，现正重建验证环境，尚未打tag或上传。
- 2026-11-02：用户明确要求“不用做windows验收”。已停止本任务的Windows VM/ISO下载，不再运行Windows宿主验收；保留已构建Windows wheel并按用户接受的范围发布。已完成的跨平台包库存/Twine检查保留，发布说明明确Windows交叉构建但无本轮Windows宿主运行证据。Linux完整release profile、GLIBC2.28检查及glibc2.28容器烟测继续保留。

## 验证结果

最终PyPI与GitHub正式非draft/non-prerelease版本各精确3项，名称和长度与本地候选清单一致；没有macOS/arm64/独立工具资产。Linux最终wheel最高GLIBC2.28，release profile完整数值/native/batch/搬迁/C++验收通过，glibc2.28容器真实10步与Graph/Plot网页通过；容器首次烟测因未将新venv/bin加PATH而无法找到fr-graph，补正PATH后通过，失败日志保留initial。Windows交叉构建与先前库存/Twine严格检查通过，用户要求停止后未进行Windows验收。公开PyPI新CPython3.12环境安装版本0.1.6、导入路径为site-packages，十步仿真、Record回读、Graph CLI/网页和Plot二进制/网页及30模板通过。Actions查询仍只有2026-10-16及10-15旧运行，无本次新任务。

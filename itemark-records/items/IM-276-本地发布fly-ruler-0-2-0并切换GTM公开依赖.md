---
id: IM-276
kind: work
group: workspace
title: 本地发布fly-ruler-0.2.0并切换GTM公开依赖
status: done
completion_note: fly-ruler 0.2.0已本地构建验收并发布到PyPI和GitHub：Linux x86_64 manylinux2.28、Windows x86_64 wheel及sdist共三文件。全新环境从公开索引安装0.2.0并通过实际运行验收；GTM已切换公开版本、独立验收并提交推送。未启动Actions，Windows虚拟机/宿主运行核验按用户要求免除；ROS2未处理。
completion_evidence: https://pypi.org/project/fly-ruler/0.2.0/；https://github.com/WindLX/FlyRuler/releases/tag/v0.2.0；不可变标签提交facd0da。GTM公开依赖提交dd99f02已推送。results/release-0.2.0/下manylinux-wheel/evidence.json（release profile）、manylinux-baseline/evidence.json（GLIBC2.28/动态依赖完整）、windows-inventory.json、sdist-inventory.json、twine-check.log、upload.log、pypi-files.json、public-provenance.json、public-acceptance.log、gtm-public-precommit.log（182 passed）、gtm-installed-public.log、docs-public-release-check.log。三文件均在两个公开渠道可见，正式发布复用IM-274已通过的全量本地门禁。
---

## 目标

本地正式发布fly-ruler 0.2.0的Linux x86_64 manylinux2.28、Windows x86_64 wheel与sdist；发布后将GTM切换公开0.2.0依赖并验收、提交和推送。

## 验收

- 复用IM-274本地门禁；不启动Actions，Windows不做虚拟机或宿主运行核验。
- Linux最终包通过release profile与manylinux符号/动态库验收；Windows交叉构建、包库存与sdist/Twine验收通过。
- 三文件上传PyPI及GitHub Release，固定v0.2.0标签不重指；公开索引独立安装并完成实际运行验证。
- 按IM-275切换GTM公开依赖/锁，独立验收后提交推送，主仓更新gitlink及安装说明。ROS2不处理。

## 当前下一步

发布与GTM切换完成。后续修复使用新版本发布，不重指v0.2.0或覆盖既有PyPI文件。

## 进展

用户明确授权正式发布，并因Actions额度不足选择本地发布；Windows虚拟机核验免除。0.2.0版本已准备，公开PyPI查询尚无此版本。
- 2026-11-11：Linux正式manylinux2.28 wheel完整release profile通过，最高GLIBC2.28且动态依赖完整；Windows交叉构建/库存、sdist和Twine三文件通过。发行提交facd0da与GTM前置9e59ebd已以skip ci推送，v0.2.0固定在facd0da。PyPI和GitHub Release均有Linux/Windows wheel与sdist三个文件，未启动Actions。开始公开索引全新安装验收及IM-275切换。

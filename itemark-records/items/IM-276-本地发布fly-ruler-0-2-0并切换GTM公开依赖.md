---
id: IM-276
kind: work
group: workspace
title: 本地发布fly-ruler-0.2.0并切换GTM公开依赖
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

本地正式发布fly-ruler 0.2.0的Linux x86_64 manylinux2.28、Windows x86_64 wheel与sdist；发布后将GTM切换公开0.2.0依赖并验收、提交和推送。

## 验收

- 复用IM-274本地门禁；不启动Actions，Windows不做虚拟机或宿主运行核验。
- Linux最终包通过release profile与manylinux符号/动态库验收；Windows交叉构建、包库存与sdist/Twine验收通过。
- 三文件上传PyPI及GitHub Release，固定v0.2.0标签不重指；公开索引独立安装并完成实际运行验证。
- 按IM-275切换GTM公开依赖/锁，独立验收后提交推送，主仓更新gitlink及安装说明。ROS2不处理。

## 当前下一步

构建两平台正式候选并验收，提交跳过Actions的发行说明与tag例外，推送GTM及主仓后上传发布。

## 进展

用户明确授权正式发布，并因Actions额度不足选择本地发布；Windows虚拟机核验免除。0.2.0版本已准备，公开PyPI查询尚无此版本。

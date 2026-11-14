---
id: IM-306
kind: work
group: workspace
title: 手动发布fly-ruler 0.3.0到GitHub
status: in_progress
completion_note: ''
completion_evidence: ''
---

## 目标

按用户授权提交0.3.0准备改动、创建并推送v0.3.0标签，手动发布GitHub Release并上传Linux、Windows wheel和sdist；不发布PyPI，不触发Actions，不触碰ROS2修改。

## 验收

标签指向本轮发行提交，远程main与标签可核对；公开GitHub Release包含且仅包含已验收的三个发行附件，名称、上传状态与文件大小一致。核对已发布Linux附件的实际下载与安装入口，记录Windows只交叉构建/静态检查的范围。IM保留提交、标签、URL、附件和证据。

## 当前下一步

复用IM-305全部有效构建验收，核对标签/Release不存在后提交；手动推送并上传，完成公开结果复核。

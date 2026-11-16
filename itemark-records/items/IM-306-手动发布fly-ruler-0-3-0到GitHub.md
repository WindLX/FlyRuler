---
id: IM-306
kind: work
group: workspace
title: 手动发布fly-ruler 0.3.0到GitHub
status: done
completion_note: 0.3.0改动已提交并推送，v0.3.0不可变标签指向bcd8b96；GitHub正式Release已发布，Linux/Windows wheel和sdist三附件均uploaded且大小与验收候选一致。已从GitHub下载Linux附件在独立环境实际安装验收通过；未上传PyPI，Windows不声称宿主运行。
completion_evidence: 发行提交bcd8b96cbd995967021cf4744f95a574189ddcde，标签v0.3.0；公开Release https://github.com/WindLX/FlyRuler/releases/tag/v0.3.0 （release id 445288042，draft=false/prerelease=false）。附件fly_ruler-0.3.0-cp39-abi3-manylinux_2_28_x86_64.whl=14622885字节、fly_ruler-0.3.0-cp39-abi3-win_amd64.whl=13933805字节、fly_ruler-0.3.0.tar.gz=11468465字节；草稿和公开API元数据/tmp/fr030-draft-verified.json、/tmp/fr030-published-release.json均核验三项uploaded及名称/大小，远程分支/标签解引用/tmp/fr030-published-refs.txt。实际GitHub下载/tmp/fr030-public-download/与安装/tmp/fr030-published-install.log，独立环境/tmp/fr030-published-env在去掉源码路径和Node的环境完成模型10步、30模板、Graph网页/CLI、Plot二进制XY、Docs六入口/深层页/404/版本/搜索字体图片与CLI，证据/tmp/fr030-published-smoke.log。沿用IM-305最终Linux release profile/GLIBC2.28及Windows PE/库存、sdist重建证据；不重复无变更数值慢测。
---

## 目标

按用户授权提交0.3.0准备改动、创建并推送v0.3.0标签，手动发布GitHub Release并上传Linux、Windows wheel和sdist；不发布PyPI，不触发Actions，不触碰ROS2修改。

## 验收

标签指向本轮发行提交，远程main与标签可核对；公开GitHub Release包含且仅包含已验收的三个发行附件，名称、上传状态与文件大小一致。核对已发布Linux附件的实际下载与安装入口，记录Windows只交叉构建/静态检查的范围。IM保留提交、标签、URL、附件和证据。

## 当前下一步

GitHub发布及发布后安装验收完成；后续PyPI正式发布和独立环境fr-docs验收亦已完成，见IM-307。后续记录随main维护，v0.3.0始终指向发行源码提交bcd8b96，不为记录更新移动标签。

## 进展

2026-11-14：用户授权实际提交、标签和手动GitHub发布，明确只上传既有三份验收产物。重新核对0.3.0六处版本、工作区候选与wheel/sdist源码内容一致、标签不存在；提交bcd8b96并推送main，再创建/推送annotated v0.3.0标签。提交带[skip ci]，标签在发行Actions排除表中。
2026-11-14：GitHub API初期出现TLS/EOF传输错误，使用HTTP/1.1后请求正常，不改变TLS校验或凭据。先创建草稿上传全部三附件，按release列表定位草稿核对大小/状态后转为正式latest Release；公开tag API和远程peeled tag均复核。发布后下载公开Linux wheel完成独立安装与实际基本工作流，结果通过。没有PyPI上传、没有移动旧标签或改动ROS2。
2026-11-14：GitHub Actions查询精确发行提交bcd8b96的结果为[]（/tmp/fr030-publication-actions.json），未触发工作流；IM-305/IM-306发布记录以单独[skip ci]提交维护，发行标签不移动。

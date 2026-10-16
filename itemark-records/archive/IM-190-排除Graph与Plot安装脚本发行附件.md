---
id: IM-190
kind: work
group: workspace
title: 排除Graph与Plot安装脚本发行附件
status: done
completion_note: 已移除v0.1.2的两个安装脚本附件，工作流不再复制脚本且上传清单仅收包文件，安装文档改为授权下载二进制；保留源码安装脚本。
completion_evidence: .github/workflows/build-wheels.yml；.github/scripts/test_release_assets.py；just check-ci、just test-ci通过；发行版本与包契约19个测试通过；just check-docs通过；build/publish-v012/github-assets.json七个uploaded资产；https://github.com/WindLX/FlyRuler/releases/tag/v0.1.2
---

## 目标

从v0.1.2移除install-graph.sh与install-plot.sh附件，后续发布排除这两个脚本，保留源码安装脚本。

## 验收

GitHub发行仅保留七个既定资产；实际工具打包回归不产出安装脚本；发布流程与安装文档一致。

## 当前下一步

本地main保存本次修复，尚未推送；后续发行需使用更新后的工作流和RELEASING.md。不移动已发布v0.1.2标签。

## 进展

GitHub两个安装脚本附件已删除，发行说明已更新。本地dist中的旧脚本移至excluded-installers，不再处于待上传目录。实际执行工作流内联打包代码的回归确认只有两个工具压缩包，包内仅程序和LICENSE。未重跑无关数值回归或完整pre-commit。

## 历史进展

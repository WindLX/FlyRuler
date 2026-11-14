---
id: IM-300
kind: work
group: docs
title: 阶段三接入文档静态产物与统一wheel和sdist发行
status: todo
completion_note: ''
completion_evidence: ''
parent: IM-297
depends_on:
- IM-299
---

## 目标

让统一fly-ruler wheel和sdist完整携带同版本文档，并保留可独立部署的静态站点产物；离线阅读不依赖源码或Node。

## 设计与接口

docs生产构建输出dist→显式暂存到fly_ruler_docs/_static→现有Maturin后端检查→wheel/sdist。扩展prepare_web及build_backend现有边界，不把API生成、uv sync、pnpm安装塞入PEP517钩子。维护API生成是显式动作，打包只检查有效产物。站点显示统一发行版本；维护工具版本与运行包版本不混用，涉及发行版本变更只走既有just set-version。

更新Maturin包清单、类型标记和静态资源收录；生成文件忽略且不提交。sdist收录预构建站点，从sdist重建wheel无需根docs或Node，仍保留原Rust构建要求。缺资源明确失败，editable与纯导入不强制先构建文档。本地build与CI共享相同暂存入口，站点只构建一次并用于各平台；不恢复独立EXE。

## 迁移范围

packages/fly_ruler/pyproject.toml、build_backend.py、scripts/prepare_web.py、justfile、发行验证器、根聚合命令和.github/workflows/build-wheels.yml及轻量检查范围。现有web-assets任务submodules:false，文档有GTM/proto/stick正文和资源来源：发布流水线须显式取得所需已固定gitlink，不默认从远端最新获取，也不能漏页。独立子仓本身不改代码。CI配置仅接线，不触发付费Actions或发布。

## 验收

实际构建wheel/sdist；临时独立环境安装，移除源码可见路径且无需Node启动fr-docs；真实深层页/搜索资源/字体/图片可取。从独立sdist重建wheel并再次运行，不只比较文件列表。记录最终压缩大小与安装大小，不把当前约14.3MB估算当实际结果。Graph/Plot仍可运行。

## 当前下一步

阶段二服务契约完成后扩展现有静态资源流水线，明确子模块正文闭包和版本来源，先本地验收再更新流水线。不得升级发布版本、推送、上传PyPI或触发Actions。

## 交付

包含Docs/Graph/Plot静态站点的候选发行物、独立站点产物和离线运行证据。依赖普通wheel ZIP压缩，不新增site.zip、解压缓存或.gz/.br副本。

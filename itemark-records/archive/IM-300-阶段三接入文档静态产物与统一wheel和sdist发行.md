---
id: IM-300
kind: work
group: docs
title: 阶段三接入文档静态产物与统一wheel和sdist发行
status: done
completion_note: Docs静态站点已接入统一wheel/sdist、本地与CI资源链；实际Linux候选独立安装及sdist重建安装验收通过。已提交f59414d，未发布。
completion_evidence: 2026-11-14：/tmp/im300-delivery/fly_ruler-0.2.0-cp39-abi3-linux_x86_64.whl（14482204字节）和fly_ruler-0.2.0.tar.gz（11331709字节）；归档检查/tmp/im300-delivery-{wheel,sdist}.json。独立wheel与sdist重建wheel实际安装验收/tmp/im300-delivery-acceptance.log、/tmp/im300-rebuilt-acceptance.log；重建日志/tmp/im300-delivery-rebuild.log。实际安装CLI与浏览器离线证据/tmp/im300-browser-evidence.json及/tmp/im300-installed-reader.png。26项阅读/资源行为与24项归档契约通过/tmp/im300-behavior-final.log；14项CI选择行为通过/tmp/im300-ci-final.log。just check-packages/check-models/check-toolkit通过/tmp/im300-root-gates.log，最终just check-docs通过/tmp/im300-docs-delivery.log，工作流Prettier解析通过/tmp/im300-workflow-format.log，git diff --check通过。未运行无关全量数学慢测、Windows/远程Actions或正式发布。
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

本阶段已提交f59414d；按用户授权进入IM-301学习主线整理。不提升版本、不上传。

## 交付

包含Docs/Graph/Plot静态站点的候选发行物、独立站点产物和离线运行证据。依赖普通wheel ZIP压缩，不新增site.zip、解压缓存或.gz/.br副本。

## 进展

2026-11-14：用户授权先提交IM-299后实施本阶段；已检查前置完成与当前工作树。将接入资源准备、Maturin及CI并做独立发行安装和sdist重建验收，不发布。
2026-11-14：IM-299已提交5c213dc。扩展prepare_web为Graph/Plot/Docs共同资源准备器；新增docs just build与包build-docs，接入Maturin包/类型标记/静态资源和缺失资源门禁，生成目录忽略。站点通过构建期smol-toml读取统一project.version并显示版本，不引入运行依赖。CLI入口改为私有_main，避免维护生成器把内部命令入口列成用户API；公开DocsServer/start/serve保持。
2026-11-14：发行web-assets按固定gitlink取得GTM/proto/stick正文，生成统一python根布局的网页artifact和独立docs-site artifact，各平台只下载不重建前端；同步轻量CI范围判定。用户/开发者文档、README、RELEASING及AGENTS事实索引已同步，人工检查AGENTS语法和上级一致性，docs30行/包26行。未触发Actions。
2026-11-14：真实生成候选wheel/sdist于/tmp/im300-delivery；wheel压缩14482204字节、安装文件49303356字节，sdist11331709字节。Docs静态949文件，原始37485422字节、wheel内压缩9792522字节；沿用ZIP DEFLATE，没有嵌套site.zip或启动解压缓存。独立静态站点位于docs/.vitepress/dist。
2026-11-14：候选wheel安装至/tmp/im300-install，在移除PYTHONPATH/源码可见路径且PATH仅含该venv的情况下，确认node/pnpm不可用，真实执行基本模型10步、Graph网页/CLI、Plot二进制XY、Docs深层页/JS/CSS/搜索资源/字体/图片/版本与CLI通过。最终sdist独立重建wheel至/tmp/im300-delivery-rebuilt，再安装到另一临时环境重复上述行为通过。安装来源均为候选wheel，不修改日常环境。
2026-11-14：实际启动安装后的fr-docs控制台服务，用已有Playwright/Chromium检查版本标题v0.2.0、公式、深层API刷新与DocsServer本地搜索；浏览器阻断所有外部域，记录externalRequests=[]与pageErrors=[]，截图/tmp/im300-installed-reader.png已查看。临时服务已请求SIGTERM关闭。相关行为26项、真实归档契约24项、CI范围14项通过；根四组静态门禁通过。Windows构建/运行及远程Actions均未执行，不作为发布兼容性证据。
2026-11-14：用户授权提交本阶段修改，提交f59414d（feat(docs): 将静态文档集成到统一发行产物）；ROS2不在提交范围。

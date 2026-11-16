---
id: IM-307
kind: work
group: workspace
title: 发布fly-ruler 0.3.0到PyPI并验收阅读启动
status: done
completion_note: fly-ruler 0.3.0的Linux/Windows wheel和sdist已成功上传正式PyPI，公开元数据三附件名称和大小与GitHub已验收产物一致。独立Python3.12.11环境从官方PyPI无缓存安装成功，core/std/docs均来自site-packages；真实fr-docs CLI版本、启动、四个页面、静态JS、404和SIGINT正常退出通过，不需要Node。
completion_evidence: 公开版本https://pypi.org/project/fly-ruler/0.3.0/；官方元数据/tmp/fr030-pypi-published.json；成功上传/tmp/fr030-pypi-upload-direct.log。三附件：fly_ruler-0.3.0-cp39-abi3-manylinux_2_28_x86_64.whl=14622885字节、fly_ruler-0.3.0-cp39-abi3-win_amd64.whl=13933805字节、fly_ruler-0.3.0.tar.gz=11468465字节。官方索引安装/tmp/fr030-pypi-install-direct.log；环境/tmp/fr030-pypi-env；行为验收/tmp/fr030-pypi-check/evidence.json、/tmp/fr030-pypi-check.log与/tmp/fr030-pypi-check/fr-docs.log。运行fr-docs --no-open实际监听127.0.0.1随机端口，首页、快速上手、Docs API和错误参照HTTP200且版本0.3.0，JS200、未知路径404，SIGINT退出0。Windows沿用IM-305交叉构建/静态验收，未做Windows宿主安装。
---

## 目标

按用户授权将GitHub已发布且验收过的fly-ruler 0.3.0 Linux/Windows wheel和sdist上传正式PyPI，随后仅从官方PyPI在独立环境安装并验证fr-docs。

## 验收

PyPI版本页列出正确的三附件及大小，版本0.3.0；不覆盖或删除既有版本。使用独立Python3.12环境从https://pypi.org/simple安装明确版本，不使用本地wheel、源码或editable来源。验证site-packages来源、版本、fr-docs --version、默认或no-open启动、真实页面/深层路径/静态资源与干净退出，记录公开URL和证据。凭据只由标准上传工具读取既有配置，不读取或输出密钥。

## 当前下一步

PyPI正式发布和独立安装、fr-docs启动验收均完成；GitHub发布见IM-306，v0.3.0标签保持不变。

## 进展

2026-11-14：官方PyPI预检0.3.0为404；使用标准Twine读取既有.pypirc，未人工读取或输出凭据。默认代理路径连续RemoteDisconnected，停止本次工具重试后再次核对无文件入库；改由同一Twine直连官方upload.pypi.org上传，三文件均成功。公开版本页https://pypi.org/project/fly-ruler/0.3.0/；官方JSON三附件名称/大小与GitHub候选一致且未yank，证据/tmp/fr030-pypi-published.json和/tmp/fr030-pypi-upload-direct.log。
2026-11-14：创建/tmp/fr030-pypi-env（Python3.12），通过禁用缓存和外部uv索引配置、明确https://pypi.org/simple仅按包名版本安装，不用本地wheel或源码。安装日志/tmp/fr030-pypi-install.log；fr-docs真实启动/HTTP/静态资源/退出验收脚本已准备，安装完成后执行。
2026-11-14：首次官方索引安装经代理下载大型依赖反复中断，停止本次安装后改为同一官方PyPI及files.pythonhosted.org直连，保留TLS验证、禁用缓存与外部uv索引配置，30包安装成功。实际验收四个页面、静态JS、404及SIGINT正常退出全部通过；未使用本地wheel、源码或editable安装，PATH移除Node。

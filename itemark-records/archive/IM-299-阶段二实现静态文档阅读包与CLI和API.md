---
id: IM-299
kind: work
group: docs
title: 阶段二实现静态文档阅读包与CLI和API
status: done
completion_note: 已完成顶层静态阅读包、CLI/API、多页路由与生命周期、API生成收录和用户/开发者文档；以临时站点及真实VitePress站点验证行为，不提前实施IM-300资源打包。
completion_evidence: 2026-11-14：最终just _check-python-docs通过（Ruff、格式、严格mypy3模块），阅读服务23 passed（/tmp/im299-final.log）；Graph20 passed/Plot8 passed（/tmp/im299-web-final.log）；维护工具20项通过（/tmp/im299-tools.log）。根check-packages通过（/tmp/im299-packages.log）；完整test-docs通过含30个引用示例失败0（/tmp/im299-docs.log），最终导航/API更新后check-docs再次通过（/tmp/im299-docs-final.log）。已有Playwright/Chromium实际访问临时包托管的完整站点，阅读页、API深链与刷新、本地搜索正常，无pageerror；截图/tmp/im299-reader.png、/tmp/im299-search.png。git diff --check通过。未构建含Docs的wheel/sdist，属于IM-300；Windows进程信号未验收，未发布。
parent: IM-297
depends_on:
- IM-298
---

## 目标

新增packages/fly_ruler/python/fly_ruler_docs，实现仅服务内置静态站点的阅读能力，不执行Python教程代码，不创建环境。

## 设计与接口

目录为__init__.py、cli.py、server.py、py.typed及构建暂存_static。公开__all__仅DocsServer/start/serve，位于文件顶部约定位置；辅助入口私有。start(*,host="127.0.0.1",port=0,open_browser=True)->DocsServer，就绪后返回；serve同参数阻塞至关闭。句柄url、close和上下文管理，关闭不终止宿主进程。fr-docs无参数等价serve，支持serve --host/--port/--no-open及--version。显式端口冲突报错；启动失败不得打开浏览器；服务可重复关闭。

静态资源通过importlib.resources定位，不依据cwd或仓库路径。按VitePress实际输出处理/、目录index、显式.html及无扩展页面链接；查询参数不改变路径匹配，缺失资源返回正确404，不做SPA全局首页回退。使用现有Starlette/Uvicorn依赖，不导入core/std业务或跨包私有_web。只对真实重复、必要的生命周期逻辑决定是否后续抽取公共基础设施，不为本次预建平台。

## 迁移范围

新增阅读包与相应行为测试；维护工具API清单增加fly_ruler_docs，API参考从源码生成；用户docs组件页、开发者docs组件页同步当前实现。此阶段使用临时静态站点夹具测试，不要求发行资源先存在；不在__init__导入时读取_static。

## 验收

真实HTTP读取首页、深层页、带查询参数的JS/CSS、404与路径越界请求；默认端口分配、端口冲突、就绪失败、后台关闭/上下文、CLI启动及中断退出；导入包不启动服务。与Graph/Plot生命周期行为回归采用最窄范围。仅测行为，不断言源码或配置文字。

## 当前下一步

本阶段完成，修改未提交；等待用户审阅后进入IM-300，接入真实静态资源、Maturin包收录、离线wheel/sdist与发行链。当前源码服务和CLI模块已验收，不能据此声称现有发布wheel已包含Docs或完整站点。

## 交付

固定公开服务契约、可测试的多页静态服务和fr-docs入口；真实站点由阶段三注入。

## 进展

2026-11-14：用户授权在提交IM-298后开始本阶段；维护工具前置事项已完成。先研究现有网页生命周期与多页静态路由，新增阅读服务及真实行为验收，不提前接入IM-300打包。
2026-11-14：IM-298及AGENTS命名更新已提交3360265。新增fly_ruler_docs静态阅读包、fr-docs CLI注册与模块入口，start/serve/DocsServer；多页路由、资源上下文与后台线程由阅读包直接拥有，无core/std业务导入。包体与真实站点注入仍属于IM-300，当前测试不依赖发行资源。
2026-11-14：新增23项真实HTTP/生命周期/CLI行为回归通过，含无扩展页、目录index、显式HTML、带查询参数资源、404/目录越界、端口冲突、浏览器就绪顺序、启动异常与提前退出、上下文异常关闭、SIGINT/SIGTERM子进程退出、缺资源CLI失败和无副作用导入。Graph20项/Plot8项通过；维护工具20项通过。API生成器新增阅读包与返回句柄构造隐藏，用户/开发者/API导航与参考同步。
2026-11-14：根just check-packages通过；just test-docs完整通过（30引用示例失败0），后续对最终文档/导航再次just check-docs通过，避免重复示例慢测。新包严格mypy3模块及Ruff通过。浏览器连接工具超时后改用已有Playwright/Chromium，对独立临时包中的真实VitePress站点检查阅读页、API深链与刷新、DocsServer本地搜索；无页面JS错误，实际截图/tmp/im299-reader.png和/tmp/im299-search.png已检查阅读页。测试专用服务已SIGTERM关闭，未修改包内真实静态资源。

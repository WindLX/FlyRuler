---
id: IM-299
kind: work
group: docs
title: 阶段二实现静态文档阅读包与CLI和API
status: todo
completion_note: ''
completion_evidence: ''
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

阶段一交付后设计最小路由与生命周期实现，运行真实请求验收；不得加入编辑器、执行接口、自动下载或任意目录托管选项。

## 交付

固定公开服务契约、可测试的多页静态服务和fr-docs入口；真实站点由阶段三注入。

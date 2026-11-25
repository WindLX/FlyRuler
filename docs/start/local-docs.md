# 离线阅读文档

安装 `fly-ruler` 后，你可以直接在本地启动与当前包版本完全匹配的完整文档站，无需源码仓库、Node 环境或网络连接。

## 启动本地文档服务

在终端执行：

```bash
fr-docs
```

默认情况下，服务会监听 `127.0.0.1` 的随机空闲端口。终端先显示启动提示，就绪后打印实际访问地址并自动打开浏览器。按 `Ctrl+C` 即可退出。

常用启动选项：

```bash
fr-docs serve --no-open     # 不自动打开浏览器，仍显示启动提示和访问地址
fr-docs serve --no-print-url # 不显示启动提示和访问地址
fr-docs serve --port 18002   # 指定固定端口
fr-docs --version            # 查看当前文档对应的发行版本
```

::: tip 远程访问提示

如需在局域网或容器外访问，可通过 `--host` 修改监听地址，并注意配合防火墙限制访问范围。

:::

## 在 Python 中嵌入文档服务

你也可以在自动化脚本或工具链中以代码方式启停文档服务：

```python
import fly_ruler_docs as docs

with docs.start(open_browser=False, print_url=False) as server:
    print(f"文档服务已就绪：{server.url}")
    # 退出上下文时自动释放端口监听与后台线程
```

- `docs.serve(...)`：阻塞当前线程运行，直到收到 `Ctrl+C`。
- `docs.start(...)`：在后台启动并在服务就绪后立即返回 `DocsServer` 句柄，支持通过 `server.close()` 显式关闭。
- 两个入口默认输出启动提示和访问地址；设置 `print_url=False` 可关闭这两行提示。

::: details 服务原理与版本说明

`fr-docs` 直接提供打包在 `fly_ruler_docs/_static/` 中的静态站点资源，启动过程保持轻量化且完全离线。页面右上角显示的版本号与已安装的 `fly-ruler` 发行版一致，随包升级同步更新。公开接口签名见[文档阅读 API](/api/docs/)，站点维护方式见[维护站点](/dev/publishing)。

:::

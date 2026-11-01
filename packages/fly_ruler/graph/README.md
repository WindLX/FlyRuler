# FlyRuler Graph 前端

Graph 是 `fly_ruler_std.runtime.graph` 的只读模型拓扑查看器。安装 `fly-ruler` 即包含网页与 Python `fr-graph` 命令，无需单独安装二进制或 Deno。

```bash
uv run fr-graph serve --artifact build/flyruler
```

本目录保留 Vue/Vite 前端，Python 后端在 `../python/fly_ruler_std/runtime/graph/`。

```bash
just setup
just build             # 构建网页并准备 Python 包资源
just dev-server serve --artifact test_data/artifact --no-open-browser
# 另一个终端运行 just dev-web
just check test test-browser
```

前端单测使用 Vitest，浏览器回归使用 Playwright。Python 服务回归归 std 测试入口。完整说明见 [用户指南](../../../docs/guide/components/graph.md)与[实现说明](../../../docs/dev/components/graph.md)。

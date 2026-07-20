# Graph HTTP API

`fly_ruler_graph` 是本地只读拓扑浏览器。先由 core 编译持久 artifact，再以 `fr-graph serve --artifact <artifact>` 或 `just dev-server serve --artifact <artifact>` 启动服务。默认地址为 `http://127.0.0.1:18001`。

## `GET /api/health`

返回当前服务状态、输入 artifact 和解析出的 system artifact：

```json
{
  "status": "ok",
  "artifact": "/path/to/artifact",
  "system": "/path/to/system-artifact"
}
```

## `GET /api/system`

返回 ArtifactStore 生成的轻量 system object。Graph 将其解释为当前层级的 Block、subsystem、暴露端口、连接与 resource metadata；表达式节点根据当前 UI 设置显示为紧凑 mini 节点或展开细节。

编译并传入 artifact：

```python
from pathlib import Path

import fly_ruler_core as fr

model = fr.Compiler(fr.CompilerSpec(artifact_dir=Path("build/flyruler"))).compile(builder)
print(model.artifact.system_path)
```

大 resource table 与大参数默认值以外置 payload 引用或摘要保留，不应在 API consumer 中假设完整数组会内联。端口、Block 和 subsystem 路径使用 FlyRuler 的 `.` / `::` 完整路径约定。

Graph API 没有编辑、保存或执行模型的端点；它只服务拓扑检查。

相关页面：[Graph 工具](/guide/graph)、[Core API](/api/core-api)、[Graph 开发](/dev/graph-dev)。

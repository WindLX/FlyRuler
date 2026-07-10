# Plot HTTP API

`fly_ruler_plot` 提供的本地 HTTP API 和 live WebSocket API。默认运行在 `http://127.0.0.1:18000`。

## `GET /api/health`

健康检查。

**响应：**

```json
{
  "status": "ok",
  "data_dir": "/path/to/results_batch"
}
```

## `GET /api/catalog`

列出数据目录中所有 Parquet 数据集，以及当前内存中的 live source。live source 的 `metadata.live` 为 `true`。

**响应：**

```json
[
  {
    "id": "simulation_data",
    "name": "simulation_data",
    "size": 1048576,
    "metadata": {
      "timestamp": "2026-06-13T10:00:00Z",
      "save_timestamp": "2026-06-13T10:00:00Z",
      "total_records": 5000,
      "columns": ["batch", "step", "time", "x:plant.x[0]", "y:position"],
      "backend": "numpy",
      "dt": 0.01,
      "n_x": 4,
      "n_u": 1,
      "n_y": 1,
      "execution_order": ["plant", "controller"],
      "compiled_model": {
        "backend": "numpy",
        "dt": 0.01,
        "n_x": 4,
        "n_u": 1,
        "n_y": 1
      }
    }
  }
]
```

## `GET /api/catalog/:sourceId`

单个数据集的详细结构（变量树、批次、时间范围）。

**响应：**

```json
{
  "batches": [0, 1, 2],
  "time_range": { "min": 0.0, "max": 10.0 },
  "variables": {
    "x": {
      "plant.x": [
        { "name": "x:plant.x[0]", "path": "x:plant.x[0]", "index": "0" },
        { "name": "x:plant.x[1]", "path": "x:plant.x[1]", "index": "1" }
      ]
    }
  },
  "columns": ["batch", "step", "time", "x:plant.x[0]", "y:position"]
}
```

`variables` 为按 `category:name` 分组的嵌套树结构，叶子节点对应实际数据列。

## `GET /api/structure/:filename`

`GET /api/catalog/:sourceId` 的兼容别名。

## `POST /api/data`

按列、批次和时间范围读取数据。

**请求体：**

```json
{
  "filename": "simulation_data",
  "batch_idx": 0,
  "columns": ["x:plant.x[0]", "y:position"],
  "t_start": 0.0,
  "t_end": 10.0,
  "max_points": 2000
}
```

| 字段         | 类型     | 说明                         |
| ------------ | -------- | ---------------------------- |
| `filename`   | string   | Parquet 文件名（不含扩展名） |
| `batch_idx`  | int      | 批次索引                     |
| `columns`    | string[] | 要查询的列名                 |
| `t_start`    | float    | 起始时间（可选）             |
| `t_end`      | float    | 结束时间（可选）             |
| `max_points` | int      | 最大返回点数（超出时降采样） |

**响应：**

```json
{
  "total_rows": 5000,
  "returned_rows": 2000,
  "data": {
    "time": [0.0, 0.01, 0.02, ...],
    "x:plant.x[0]": [1.0, 0.98, 0.94, ...],
    "y:position": [1.0, 0.98, 0.94, ...]
  }
}
```

降采样策略：当总行数超过 `max_points` 时，服务端使用均匀间隔抽样。

## `POST /api/series/query`

按条件查询时间序列（支持多个 source/batch 组合）。

**请求体：**

```json
{
  "selections": [
    { "sourceId": "simulation_data", "batch": 0, "column": "y:position" },
    { "sourceId": "simulation_data", "batch": 1, "column": "y:position" }
  ],
  "timeRange": { "start": 0.0, "end": 5.0 },
  "maxPoints": 1600
}
```

| 字段                    | 类型     | 说明             |
| ----------------------- | -------- | ---------------- |
| `selections`            | object[] | 查询序列列表     |
| `selections[].sourceId` | string   | 数据集 id        |
| `selections[].batch`    | int      | 批次索引         |
| `selections[].column`   | string   | 列名             |
| `timeRange`             | object   | 时间范围（可选） |
| `timeRange.start`       | float    | 起始时间         |
| `timeRange.end`         | float    | 结束时间         |
| `maxPoints`             | int      | 最大返回点数     |

**响应：**

```json
{
  "series": [
    {
      "key": "simulation_data::0::y:position",
      "sourceId": "simulation_data",
      "batch": 0,
      "column": "y:position",
      "points": [[0.0, 1.0], [0.01, 0.98], ...],
      "stats": { "min": 0.0, "max": 2.0, "last": 1.2, "start": 0.0, "end": 5.0 }
    }
  ]
}
```

## `GET /api/events`

SSE 实时推送端点。连接时返回：

```
data: {"type":"connected"}
```

数据目录发生变化时广播：

```
data: {"type":"catalogChanged"}
```

## `GET /api/live/ws`

实时曲线 WebSocket 端点。它服务两类连接：

- producer：仿真程序或 `LivePlotSink` 推送 schema 和 rows。
- viewer：前端订阅 live source，接收历史 buffer 和增量 append。

### Producer 消息

注册或更新数据源 schema：

```json
{
  "type": "schema",
  "source_id": "px4_hil",
  "columns": ["batch", "step", "time", "x:pos[0]", "y:altitude"],
  "metadata": {
    "backend": "native",
    "dt": 0.0025
  }
}
```

追加数据行：

```json
{
  "type": "append",
  "source_id": "px4_hil",
  "rows": [
    {
      "batch": 0,
      "step": 10,
      "time": 0.025,
      "x:pos[0]": 1.2,
      "y:altitude": 100.0
    }
  ]
}
```

清空某个 live source：

```json
{ "type": "reset", "source_id": "px4_hil" }
```

标记 producer 结束：

```json
{ "type": "end", "source_id": "px4_hil" }
```

### Viewer 消息

订阅所有 live source：

```json
{ "type": "subscribe" }
```

订阅单个 live source：

```json
{ "type": "subscribe", "source_id": "px4_hil" }
```

### Server 下发消息

server 会向 viewer 下发：

- `schema`：live source 的列和元数据。
- `append`：历史 buffer 或增量行。
- `status`：source 状态，例如 producer 已结束。
- `error`：消息格式错误或 source 不存在。

live source 同时出现在 `GET /api/catalog` 中，`metadata.live=true`。`POST /api/series/query` 可以查询 live source 的内存 buffer；Parquet 文件仍通过 DuckDB 查询。

## `GET /api/workspace`

读取工作区快照（图表布局、曲线样式、面板状态）。

**响应：** 返回当前存储的 `WorkspaceSnapshot` JSON，无快照时返回 `null`。

## `PUT /api/workspace`

保存工作区快照。

**请求体：** `WorkspaceSnapshot` JSON 对象。

**响应：**

```json
{ "status": "ok" }
```

## `DELETE /api/cache`

清理所有缓存数据（workspace 文件等）。

**响应：**

```json
{
  "status": "ok",
  "message": "Cache cleared",
  "path": "/home/user/.cache/fr-plot",
  "removed": 3
}
```

## 工作区持久化

工作区快照文件存储在平台缓存目录中：

- Linux: `~/.cache/fr-plot/workspaces/{datadir_sha1}.json`
- macOS: `~/Library/Caches/fr-plot/workspaces/{datadir_sha1}.json`
- Windows: `%LOCALAPPDATA%/fr-plot/Cache/workspaces/{datadir_sha1}.json`

首次访问时自动从旧的 `.runtime/workspaces/` 路径迁移。

## 相关页面

- [Plot 工具 (用户手册)](/guide/plot)
- [Plot 开发](/dev/plot-dev)

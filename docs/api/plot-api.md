# Plot HTTP API

`fly_ruler_plot` 提供的本地 HTTP API。默认运行在 `http://127.0.0.1:5173`。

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

列出数据目录中所有 Parquet 数据集。

**响应：**

```json
[
  {
    "id": "abc123",
    "filename": "simulation_data",
    "batches": 3,
    "columns": 45,
    "time_range": [0.0, 10.0]
  }
]
```

## `GET /api/catalog/:id`

单个数据集的详细信息。

**响应：**

```json
{
  "id": "abc123",
  "filename": "simulation_data",
  "batches": 3,
  "columns": 45,
  "time_range": [0.0, 10.0],
  "variables": [
    {
      "name": "x:plant.x",
      "children": [
        {"name": "x:plant.x[0]", "type": "scalar"},
        {"name": "x:plant.x[1]", "type": "scalar"}
      ]
    }
  ]
}
```

## `GET /api/structure/:filename`

返回变量结构、批次信息和时间范围。

**响应：**

```json
{
  "batches": [0, 1, 2],
  "time_range": [0.0, 10.0],
  "variables": [...],
  "columns": ["batch", "step", "time", "x:plant.x[0]", ...]
}
```

`variables` 为嵌套树结构，叶子节点对应实际数据列。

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
| `t_start`    | float    | 起始时间                     |
| `t_end`      | float    | 结束时间                     |
| `max_points` | int      | 最大返回点数（超出时降采样） |

**响应：**

```json
{
  "time": [0.0, 0.01, 0.02, ...],
  "columns": {
    "x:plant.x[0]": [1.0, 0.98, 0.94, ...],
    "y:position": [1.0, 0.98, 0.94, ...]
  }
}
```

降采样策略：当 `len(time)` 超过 `max_points` 时，服务端使用均匀间隔抽样。

## `POST /api/series/query`

按条件查询时间序列（支持多个 file/batch 组合）。

**请求体：**

```json
{
  "series": [
    {
      "filename": "simulation_data",
      "batch_idx": 0,
      "column": "y:position"
    },
    {
      "filename": "simulation_data",
      "batch_idx": 1,
      "column": "y:position"
    }
  ],
  "t_start": 0.0,
  "t_end": 5.0,
  "max_points": 1000
}
```

| 字段                 | 类型     | 说明         |
| -------------------- | -------- | ------------ |
| `series`             | object[] | 查询序列列表 |
| `series[].filename`  | string   | 文件名       |
| `series[].batch_idx` | int      | 批次索引     |
| `series[].column`    | string   | 列名         |
| `t_start`            | float    | 起始时间     |
| `t_end`              | float    | 结束时间     |
| `max_points`         | int      | 最大返回点数 |

**响应：**

```json
{
  "series": [
    {
      "filename": "simulation_data",
      "batch_idx": 0,
      "column": "y:position",
      "time": [0.0, 0.01, ...],
      "values": [1.0, 0.98, ...]
    }
  ]
}
```

## 工作区持久化

用户布局和曲线设置保存在 `.runtime/workspaces/{datadir_sha1}.json`。

### `WorkspaceSnapshot`

```typescript
interface WorkspaceSnapshot {
  version: string;
  charts: ChartModel[];
  activeChartIndex: number;
}

interface ChartModel {
  id: string;
  curves: CurveModel[];
  timeRange: [number, number] | null;
  syncTimeRange: boolean;
  layout: { x: number; y: number; w: number; h: number };
}

interface CurveModel {
  id: string;
  source: string;       // filename
  batchIdx: number;
  column: string;
  style: CurveStyle;
  visible: boolean;
}

interface CurveStyle {
  color: string;
  lineType: 'solid' | 'dashed' | 'dotted';
  lineWidth: number;
}
```

## 相关页面

- [Plot 工具 (用户手册)](/guide/plot)
- [Plot 开发](/dev/plot-dev)

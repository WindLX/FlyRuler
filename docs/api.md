# API 概览

FlyRuler 当前公开的接口主要分为两类：

- Python API
- 本地 HTTP API

## Python API

### `fly_ruler_core`

面向：

- 拓扑建模
- 编译
- 序列化

### `fly_ruler_std`

面向：

- 后端
- 标准 Block
- 运行时
- Recorder

## 本地 HTTP API

当前只有 `fly_ruler_plot` 提供本地 HTTP API。

### `GET /api/health`

健康检查。

### `GET /api/files`

列出数据目录中的 Parquet 数据集。

### `GET /api/structure/:filename`

返回：

- `batches`
- `time_range`
- `variables`
- `columns`

### `POST /api/data`

请求体：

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

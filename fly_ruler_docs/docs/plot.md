# fly_ruler_plot

## 定位

`fly_ruler_plot` 是本地结果检查工具，用于读取 `fly_ruler_std` 记录出的 Parquet 数据并在浏览器中交互式分析。

## 主要功能

- 文件发现
- 批次与时间范围选择
- 变量树展示
- 多图表联动
- 同源本地 API

## 启动

```bash
cd toolkit/fly_ruler_plot
pnpm install
pnpm dev -- --data-dir ../../results_batch
```

## 部署

```bash
pnpm build
pnpm start -- --data-dir ../../results_batch
```

## API

### `GET /api/health`

返回服务状态与当前数据目录。

### `GET /api/files`

列出可用数据集。

### `GET /api/structure/:filename`

返回变量结构、批次与时间范围。

### `POST /api/data`

按列、批次、时间范围读取数据。

## 数据格式要求

- `batch`
- `step`
- `time`
- `x:*`
- `y:*`
- `u:*`
- 其他符合 `category:name` 规则的列

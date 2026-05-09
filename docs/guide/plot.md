# Plot 工具

`fly_ruler_plot` 是本地数据可视化工具，用于读取 Recorder 输出的 Parquet 文件并在浏览器中交互式分析。

## 启动

```bash
cd toolkit/fly_ruler_plot
pnpm install

# 开发模式
pnpm dev --data-dir ../../packages/fly_ruler_std/results_batch

# 生产模式
pnpm build
pnpm start --data-dir ../../packages/fly_ruler_std/results_batch
```

浏览器打开 `http://127.0.0.1:5173`。

## 基本操作

1. **加载数据**：工具启动后自动扫描 `--data-dir` 中的 Parquet 文件，列出可用数据集
2. **浏览变量**：左侧变量树按 `x:`、`y:`、`u:` 等前缀分类，点击展开查看各信号
3. **绘制曲线**：将变量从树中拖入图表区域，自动绘制时间曲线
4. **多图管理**：支持多图表网格布局，拖动边缘调整大小
5. **曲线样式**：点击图例可修改颜色、线型、线宽和可见性
6. **时间范围**：底部滑块可选择显示的时间区间
7. **工作区记忆**：布局和曲线设置自动保存在 `.runtime/workspaces/` 中，下次打开自动恢复

## 技术栈

- 后端：Express.js + TypeScript + DuckDB（原生 Parquet 查询）
- 前端：Vue 3 + Pinia + ECharts
- 单进程 Node.js，无 Python 依赖

## 数据要求

Recorder 生成的 Parquet 文件需包含以下列：

| 列名                                    | 说明               |
| --------------------------------------- | ------------------ |
| `batch`                                 | 批次索引           |
| `step`                                  | 步号               |
| `time`                                  | 仿真时间           |
| `x:*`, `y:*`, `u:*`, `p:*`, `monitor:*` | 按前缀组织的信号列 |

列命名必须遵循 [Modeling Conventions](/guide/conventions) 中的规则。

## API

Plot 工具提供了本地 HTTP API，完整文档见 [Plot HTTP API](/api/plot-api)。

## 相关页面

- [Recorder](/guide/runtime/recorder)
- [Modeling Conventions](/guide/conventions)
- [Plot 开发](/dev/plot-dev)

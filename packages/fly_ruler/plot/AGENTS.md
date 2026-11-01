# fly_ruler_plot

维护Python定义曲线的浏览器呈现与交互，不负责数据文件选择。

## 事实源与入口

- **约定**：命令以本目录 `just --list` 为准；`check/test` 检查前端，`build` 准备 Python 包内网页，`test-browser` 使用真实 Python 服务。
- `src/`、`tests/` —— Vue/ECharts 呈现、二进制请求与浏览器回归
- `../python/fly_ruler_std/runtime/plot/` —— Python View、数据快照与 HTTP 领域接口

## 本目录特有边界

- **必须**：Vue使用Composition API、`<script setup>`与TypeScript strict，共享状态使用Pinia，大数组使用shallowRef。
- **必须**：Python与前端的呈现字段及小端float64 XY协议同步，曲线标识全View唯一，不随标签和面板变化。
- **必须**：一般XY保持原始样本顺序和断点，缩放后按需取细节，精确读数来自原始样本。
- **必须**：两种语言文案同步维护；前端只编辑已登记曲线的呈现，不加载记录目录或执行脚本。
- **约定**：网页随wheel/sdist分发，不维护CLI、Deno、DuckDB或独立二进制。

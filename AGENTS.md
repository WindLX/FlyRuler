# fly_ruler_plot 工作指南

## 项目用途

`fly_ruler_plot` 是 Parquet 与 live WebSocket 仿真数据浏览器：Deno/Hono/DuckDB 提供查询 API 与单文件 CLI，Vue 3/Pinia/ECharts 提供交互式曲线工作区。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；格式化：`just fmt`。
- 开发：`just dev-server` 与 `just dev-web`；检查与测试：`just check`、`just test`。
- production build：`just build`；交付前：`just pre-commit`。

## 本项目约束

- Vue 使用 Composition API、`<script setup>` 与 TypeScript strict；共享状态放 Pinia。
- Parquet metadata、HTTP/live WebSocket schema 与前端 types 必须同步。
- 列名保持 `category:path[index]`，系统列 `batch/step/time` 不混入变量树。
- DuckDB 查询参数必须校验，文件路径和列名不得由未验证字符串拼接 SQL。
- i18n 文案同步维护 `zh-CN` 与 `en-US`。
- production build 必须先构建前端 `dist/`，再执行 Deno compile。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。

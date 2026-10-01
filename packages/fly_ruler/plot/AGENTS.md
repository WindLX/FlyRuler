# fly_ruler_plot

面向落盘 Parquet 仿真数据的浏览器，提供查询 API、CLI 和交互式曲线工作区。

## 事实源与入口

- **约定**：命令以 `just --list` 为准；安装/格式化用 `just setup` / `just fmt`，开发 `just dev-server` / `just dev-web`，检查/测试/构建 `just check` / `just test` / `just build`。
- **约定**：交付使用 `just pre-commit`。
- `src/`、`server/` —— Parquet 查询、HTTP schema 与曲线界面

## 本目录特有边界

- **必须**：Vue 使用 Composition API、`<script setup>` 和 TypeScript strict；共享状态使用 Pinia。
- **必须**：Parquet metadata、HTTP schema 与前端 types 同步。
- **必须**：列名保持 `category:path[index]`，系统列 `batch/step/time` 不进入变量树。
- **必须**：DuckDB 参数经过校验；文件路径和列名不得由未验证字符串拼接 SQL。
- **必须**：i18n 文案同步维护 `zh-CN` 和 `en-US`。
- **必须**：production build 先构建前端 `dist/`，再执行 Deno compile。

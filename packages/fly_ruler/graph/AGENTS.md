# fly_ruler_graph

读取 core 编译 artifact 的拓扑浏览器，提供 Deno/Hono API 与 Vue 图形界面。

## 事实源与入口

- **约定**：命令以 `just --list` 为准；安装/格式化用 `just setup` / `just fmt`，开发 `just dev-server` / `just dev-web`，检查/测试/构建 `just check` / `just test` / `just build`。
- **约定**：交付使用 `just pre-commit`。
- `src/`、`server/` —— manifest API、拓扑界面与布局

## 本目录特有边界

- **必须**：Vue 使用 Composition API、`<script setup>` 和 TypeScript strict；共享状态使用 Pinia。
- **必须**：server schema 与 `src/types` 同步，端口/连接路径保持 core 完整 path 语义。
- **必须**：默认视图展示模型语义拓扑；expression mini node 不改变真实连接关系。
- **必须**：subsystem/breadcrumb 导航在最终布局后一次性重置 viewport。
- **必须**：i18n 文案同步维护 `zh-CN` 和 `en-US`。
- **必须**：production build 先构建前端 `dist/`，再执行 Deno compile。

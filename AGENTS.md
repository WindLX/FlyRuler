# fly_ruler_graph 工作指南

## 项目用途

`fly_ruler_graph` 是读取 core 编译 artifact 的拓扑浏览器：Deno/Hono 校验 manifest 并提供 API 与单文件 CLI，Vue 3/Pinia/Vue Flow 提供层级图、布局和检查界面。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；格式化：`just fmt`。
- 开发：`just dev-server` 与 `just dev-web`；检查与测试：`just check`、`just test`。
- production build：`just build`；交付前：`just pre-commit`。

## 本项目约束

- Vue 使用 Composition API、`<script setup>` 与 TypeScript strict；共享状态放 Pinia。
- server schema 与 `src/types` 必须同步，端口/连接路径保持 core 的完整 path 语义。
- 默认视图展示模型语义拓扑；expression mini node 不能改变真实连接关系。
- subsystem/breadcrumb 导航需在最终布局后一次性重置 viewport，避免旧节点聚焦。
- i18n 文案同步维护 `zh-CN` 与 `en-US`。
- production build 必须先构建前端 `dist/`，再执行 Deno compile。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。

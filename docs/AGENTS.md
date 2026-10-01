# fly_ruler_docs

FlyRuler 的 VitePress 文档站，维护用户指南、开发架构和公共 API 文档。

## 事实源与入口

- **约定**：命令以 `just --list` 为准；本地开发 `just dev`，格式化 `just fmt`，检查/构建 `just check`、`just build`，测试 `just test`，交付 `just pre-commit`。
- **约定**：文档描述当前实现；代码和配置是实现事实源，历史过程不作为兼容说明。
- `.vitepress/config.mts` —— 页面路由与侧边栏登记
- `maintain/` —— 开发、架构与 API 说明

## 本目录特有边界

- **必须**：公共 API、CLI、模型布局或协议变化同步相关文档与侧边栏。
- **必须**：新增页面在 `.vitepress/config.mts` 登记，路由与 Markdown 文件路径一致。
- **必须**：数学公式、代码块语言和命令通过 VitePress production build。
- **禁止**：文档保留已删除组件、旧路径或 GTM `Airframe` 结构；示例使用完整 FlyRuler path 和当前 runtime API。
- **约定**：AI 编码行为规则归项目 `AGENTS.md`；本站说明规范与维护方法。

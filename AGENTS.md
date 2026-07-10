# fly_ruler_docs 工作指南

## 项目用途

`fly_ruler_docs` 是 FlyRuler 的 VitePress 文档站，覆盖用户指南、开发者架构与公共 API。文档描述当前实现，不作为历史兼容层或另一份源码事实源。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；本地开发：`just dev`。
- 格式化：`just fmt`；检查与构建：`just check`、`just build`。
- 预览：`just preview`；测试：`just test`；交付前：`just pre-commit`。

## 本项目约束

- 公共 API、CLI、模型布局或协议变化必须同步对应文档与侧边栏。
- 路由和 Markdown 文件路径一致；新增页面必须在 `.vitepress/config.mts` 注册。
- 数学公式、代码块语言和命令必须能通过 VitePress production build。
- 架构描述引用真实模块边界，不保留已删除组件、旧路径或 GTM `Airframe` 结构。
- 示例优先使用完整 FlyRuler path 和当前单步 runtime API。
- AI 编码行为规则只放各项目 `AGENTS.md`；本站解释其设计与维护方法。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。

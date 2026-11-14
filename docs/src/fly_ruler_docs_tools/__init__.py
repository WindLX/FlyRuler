"""FlyRuler 文档站的工具包，`fr-docs-dev` 命令的实现。

按三个方向分层，依赖只能从外向内：

- `policy/`：注释与正文规范，以及全仓 docstring 风格门禁。
- `reference/`：API 参考的公开面判据、生成与漂移校验。
- `runtime/`、`site.py`：示例执行、站点格式化这些对外部工具的调用。
"""

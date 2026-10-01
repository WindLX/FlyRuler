# Block 声明与发现

当前 `fly_ruler_std` 不维护全局 `@register` / `catalog()` Block 注册表。标准 Block 由各子包的显式导出组成：`physics`、`wind`、`continous`、`actuator` 和 `discrete`。

新增 Block 时：

1. 使用 `@fr.block` 和 Pydantic `*Config` 声明实现；
2. 在对应子包 `__init__.py` 与 `fly_ruler_std.blocks` 中显式导出；
3. 增加 Block 行为、后端语义和配置边界测试；
4. 更新 [Block 总览](/guide/blocks/) 与对应页面。

Graph 发现的是某个已声明系统实例中的 Block/topology，不是 std 的全局 Block catalogue。需要自动化 UI catalogue 的上层工具应建立在显式 package exports 与文档元数据之上，而不假设运行时 registry 存在。

相关页面：[Block 开发](/dev/std/block-dev)、[标准库架构](/dev/std/)、[Graph 工具](/guide/graph)。

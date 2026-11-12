# effects 布局历史输入

这两份最小 ModelProgram 来自 fly-ruler 0.2.0 的同一声明，plan_key 相同，但 HashMap 遍历使 effects 槽位不同。它们只包含数值教学模型，无外部资源。

源声明与独立手算预期在 `test_effects_layout.py`；原始取证来自本地 `results/effects_layout_identity_20261112/` 的两次保存。保留原 manifest、计划和描述，不手工规范化旧布局。

测试从真实历史输入读取并重新生成目标，验证新身份区分旧布局、共享缓存及具名数值正确；不是对 JSON 文本的检查。新生成模型的规范排序由 Rust 单测及公开 prepare 回归验证。

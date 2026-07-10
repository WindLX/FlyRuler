# fly_ruler_rl 工作指南

## 项目用途

`fly_ruler_rl` 提供 FlyRuler `CompiledModel` 的强化学习环境包装与 JAX 算法组件，覆盖 NumPy、JAX 和 CasADi-native 执行。算法保持模型无关，不在包内引入具体飞行器逻辑。

## 工具链与验证

- 查看命令：`just --list`；安装：`just setup`；格式化：`just fmt`。
- 局部测试：`just test-one <path>`；完整检查与测试：`just check`、`just test`。
- 覆盖率：`just test-coverage`；交付前：`just pre-commit`。

## 本项目约束

- 保持 mypy strict；环境 state、hook 与 metric 使用明确 dataclass/Protocol 类型。
- JAX 热路径必须可 `jit`/`vmap`：不用数据相关 Python 分支、动态 shape 或宿主 NumPy 转换。
- PRNG key 显式传递，训练与 reset 不依赖隐式全局随机状态。
- NumPy/JAX/CasADi 环境遵守同一单步 `discrete_fn` 契约和状态更新语义。
- 算法只通过用户 hook 获取 observation、reward、done 与 reset，不耦合具体模型路径。
- backend 或环境 API 变化需增加跨后端回归并同步 README/docs。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。

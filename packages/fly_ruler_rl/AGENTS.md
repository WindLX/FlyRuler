# fly_ruler_rl

`CompiledModel` 的强化学习环境包装与 JAX 算法组件；算法保持模型无关。

## 事实源与入口

- **约定**：命令以 `just --list` 为准；安装/格式化用 `just setup` / `just fmt`，测试用 `just test-one <path>`，项目门 `just check` / `just test` / `just pre-commit`。
- **约定**：覆盖率使用 `just test-coverage`。
- `src/`、`tests/` —— 环境 API、算法实现和 backend 回归

## 本目录特有边界

- **必须**：mypy strict；环境 state、hook 和 metric 使用明确 dataclass/Protocol 类型。
- **必须**：JAX 热路径支持 `jit`/`vmap`，不使用数据相关 Python 分支、动态 shape 或宿主 NumPy 转换。
- **必须**：显式传递 PRNG key；NumPy/JAX/CasADi 环境遵守相同 `discrete_fn` 与状态更新语义。
- **禁止**：算法耦合具体模型路径；observation、reward、done、reset 通过用户 hook 获取。
- **必须**：backend 或环境 API 变化增加跨 backend 回归并同步 README/docs。

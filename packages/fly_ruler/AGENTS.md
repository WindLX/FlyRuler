# fly-ruler

管理 core/std Python 发行及独立分发的 Graph/Plot 工具，保持共同版本与各自验证入口。

## 事实源与入口

- **约定**：命令以本目录 `just --list` 为准；安装 `setup`，CPU JAX `setup jax`，扩展 `_build-dev`，Python wheel `build`；工具在各自目录 `just build`。
- **约定**：core/std 窄检查为 `_check-python-core` / `_check-python-std`；下划线配方不显示在默认列表，但可直接调用；Rust 验证显式使用 `rust/Cargo.toml`。
- **约定**：本包 `check/test` 覆盖 Python/Rust、发行验收程序及已交付示例；命令平铺并逐项写中文说明。Graph/Plot 由根 toolkit 分组校验，避免重复执行。
- `../../docs/dev/components/core.md` —— core 范式、时序与修改入口
- `../../docs/dev/components/std.md` —— std 工程能力及记录回读
- `python/`、`rust/`、`tests/`、`graph/`、`plot/` —— 实现与分层验证

## 本目录特有边界

- **必须**：发行名为 `fly-ruler`；保留 `fly_ruler_core`、`fly_ruler_std`、`fly_ruler_core._core`、`fr-graph`、`fr-plot`。
- **必须**：保留 `.pyi`、`py.typed` 和全部 codegen 模板；共同版本同步 Python/Rust 和两个工具。
- **必须**：core/std 支持的公开入口显式声明 `__all__`；std 功能包在 `__init__.py` 声明，内部文件无需声明，导航命名空间仅索引入口；空列表表示无公开对象，具体约定见根 `CONTRIBUTING.md`。
- **必须**：保持 Rust model、ir、compiler、ffi 分层；FFI 不承载核心算法，可恢复输入错误返回结构化 diagnostic。
- **必须**：PyO3 变化同步 `_core.pyi`、wrapper、回归与正式参考。
- **必须**：core strict mypy 与 std 现有类型边界分开检查；不能以合并配置降低 core 严格度。
- **必须**：Python wheel 只收录 core/std 与原生扩展；Graph/Plot 各自 `just build` 从干净 staging 收录前端与运行依赖，作为独立二进制发布，不写入 wheel。
- **禁止**：统一全部 SDK Cargo workspace 或将硬件本地来源设为默认安装前提。

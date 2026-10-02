# fly-ruler

统一发行 core、std、Graph 与 Plot，保留两个 Python 导入名和独立内部验证。

## 事实源与入口

- **约定**：命令以本目录 `just --list` 为准；安装 `setup`，CPU JAX `setup-jax`，扩展 `build-dev`，工具 `build-tools`，发行 `build-wheel`。
- **约定**：core/std 窄检查为 `check-python-core` / `check-python-std`；Rust 验证显式使用 `rust/Cargo.toml`。
- **约定**：本包 `check/test` 覆盖四件套及发行脚本/已交付示例；底层单项 recipe 用 `[private]` 隐藏，仍可直接调用。根分组各自承担实现、模型、工具与文档验证。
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
- **必须**：工具从干净 staging 构建，收录前端与运行依赖；wheel scripts 只含本次两个可执行文件，不在其中运行工具；出现自解包缓存导致 uv 安装失败时先执行 `just build-tools` 重建发行数据。
- **禁止**：统一全部 SDK Cargo workspace 或将硬件本地来源设为默认安装前提。

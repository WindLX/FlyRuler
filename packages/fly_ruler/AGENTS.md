# fly-ruler

管理 core/std/docs 与 Graph/Plot/Docs 网页的统一 Python 发行，保持共同版本与各自验证入口。

## 事实源与入口

- **约定**：命令以本目录 `just --list` 为准；安装 `setup`，CPU JAX `setup jax`，扩展 `_build-dev`，Python wheel `build`；工具在各自目录 `just build`。
- **约定**：core/std 窄检查为 `_check-python-core` / `_check-python-std`；下划线配方不显示在默认列表，但可直接调用；Rust 验证显式使用 `rust/Cargo.toml`。
- **约定**：版本号只由 `just set-version X.Y.Z` 修改，它一次写入全部来源（Python 包、Rust crate、`rust/Cargo.lock`、根 `uv.lock`、Graph/Plot 的 `package.json`）；`just version` 只读盘点，`just check` 里的 `_check-version` 校验这些来源一致并 lint 版本脚本。发布 tag 版本与它们同源，根 justfile 的 `check-versions` 汇总三个包的版本校验。
- **约定**：本包 `check/test` 覆盖 Python/Rust、发行验收程序及已交付示例；命令平铺并逐项写中文说明。Graph/Plot Python 归 std；两个前端由根 toolkit 分组校验。
- **约定**：`examples/` 是主要教学入口，注释密度对齐 `examples/mainline/hybrid_system.py`：模块 docstring 写主题、运行命令与预期结果，逻辑段前说明这一步做什么、为什么，单位、坐标系与易错点写在行内。改完示例跑 `just test-examples`。
- **约定**：主仓文档用 `# #region <name>` / `# #endregion <name>` 片段引用示例文件；改示例时保留 region 名称与相对顺序，两个 region 不能交叉。改完示例与文档跑 `cd ../../docs && just check`，再跑 `just test`（它会执行已交付示例并比对 API 页面）。
- `../../docs/dev/components/core.md` —— core 范式、时序与修改入口
- `../../docs/dev/components/std.md` —— std 工程能力及记录回读
- `python/`、`rust/`、`tests/`、`graph/`、`plot/` —— 实现与分层验证

## 本目录特有边界

- **必须**：发行名为 `fly-ruler`；保留 `fly_ruler_core`、`fly_ruler_std`、`fly_ruler_core._core`、`fly_ruler_docs`、`fr-graph`、`fr-docs`。
- **必须**：保留 `.pyi`、`py.typed` 和全部 codegen 模板；共同版本同步 Python/Rust 和两个工具。
- **必须**：core/std 支持的公开入口显式声明 `__all__`；std 功能包在 `__init__.py` 声明，内部文件无需声明，导航命名空间仅索引入口；空列表表示无公开对象，具体约定见根 `CONTRIBUTING.md`。
- **必须**：保持 Rust model、ir、compiler、ffi 分层；FFI 不承载核心算法，可恢复输入错误返回结构化 diagnostic。
- **必须**：PyO3 变化同步 `_core.pyi`、wrapper、回归与正式参考。
- **必须**：core strict mypy 与 std 现有类型边界分开检查；不能以合并配置降低 core 严格度。
- **必须**：Python wheel/sdist 收录 core/std/docs、原生源码或扩展与 Graph/Plot/Docs 网页；`build-graph`、`build-plot`、`build-docs` 通过共用准备器写入包资源，Plot 不提供 CLI 或独立二进制。
- **禁止**：统一全部 SDK Cargo workspace 或将硬件本地来源设为默认安装前提。

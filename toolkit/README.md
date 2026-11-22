# toolkit

FlyRuler 工作区的**交互式可视化与离线资产工具层**。本目录当前只有一个成员：`toolkit/fly-ruler-viz`。

> 关于 `.notebook`：本任务的原始要求是「先阅读 `.notebook`，再为 toolkit 下的 API/demo/core 应用创建文档」。经全仓检索（仓库根、`/home/windlx/Work/Project/AircraftModels/`、用户主目录）确认**本机不存在 `.notebook` 文件或目录**，检索只命中第三方包内的同名图标文件。因此本文件与 `toolkit/fly-ruler-viz/DOCUMENTATION.md` 全部以源码、`justfile`、`project.godot` 与 `AGENTS.md` 为唯一事实源撰写。

## 本目录的职责

- 提供消费 `packages/fly_ruler_proto` 数据的三维可视化应用，把仿真/遥测数据渲染成可操控的场景、HUD 与可回归比对的截图产物。
- 提供离线资产构建链路（Blender 脚本 + 审计脚本），把外部模型源文件转换成运行时使用的 `.glb`。
- 不承载仿真核心：飞行器建模、编译、代码生成、执行、分析与绘图都在 `packages/fly_ruler` 下，可视化层只做「读数据、画图、交互」。

## 与相邻成员的关系

| 相邻成员 | 职责 | 与本目录的关系 |
| --- | --- | --- |
| `packages/fly_ruler`（`python/fly_ruler_core`、`python/fly_ruler_std`、`rust/`） | 飞行器模型的声明、编译、代码生成与执行 | 上游仿真事实源；viz 不引用其 Python 代码 |
| `packages/fly_ruler/graph`、`packages/fly_ruler/plot` | Graph/Plot 的前端、服务端与绘图工具 | 与 viz 无关。根 `just check-toolkit`、`just test-toolkit` 指的是它们，**不是**本 `toolkit/` 目录 |
| `packages/fly_ruler_proto` | 跨语言 proto 定义与运行时；`bindings/godot/` 产出 Godot GDExtension | viz 通过 `toolkit/fly-ruler-viz/addons/fly_ruler_proto/` 消费它，由 `just install-addon` 生成 |
| `packages/fly_ruler_px4`、`packages/fly_stick` | PX4 与 fly_stick 集成 | 与 viz 无直接依赖 |

根 `justfile:92` 的 `check-toolkit`（及 `justfile:100` 的 `test-toolkit`）覆盖的是 Graph/Plot 与安装器测试代码，**不是**本 `toolkit/` 目录；本目录的 Godot 校验走 `check-viz-sensitive`（`justfile:128`）、`test-viz-sensitive`（`justfile:132`）、`build-viz-sensitive`（`justfile:136`），三者内部执行 `cd toolkit/fly-ruler-viz && just check|test|build`。

## `fly-ruler-viz` 是什么

`toolkit/fly-ruler-viz` 是一个 Godot 4.7 桌面可视化应用，本身是一个**嵌套 git 仓库**（根仓库把它登记为子模块路径：`git ls-files toolkit` 只有 `toolkit/fly-ruler-viz` 一条，根仓 `git status` 会显示 `M toolkit/fly-ruler-viz`），首次使用需 `git submodule update --init toolkit/fly-ruler-viz`（见 `docs/start/installation.md#从源码工作区安装`）。因此本文件（`toolkit/README.md`）位于**根仓库**，而 [`toolkit/fly-ruler-viz/DOCUMENTATION.md`](fly-ruler-viz/DOCUMENTATION.md) 位于**该嵌套仓库**。

- 渲染后端：Forward+，物理引擎 Jolt Physics，严格类型 GDScript（`toolkit/fly-ruler-viz/project.godot`）。
- 应用名与入口：`config/name="fly_ruler_viz"`，`run/main_scene="res://scenes/main.tscn"`。
- 相机：autoload `PhantomCameraManager`（第三方 Phantom Camera 插件）+ 自研 `features/camera/camera_controller.gd`，支持 orbit / cockpit / free 三种模式（数字键 1/2/3）。
- 数据来源：`packages/fly_ruler_proto` 的多机 UDP 流，经 `features/runtime/runtime_controller.gd` 的线程边界转成主线程快照。
- 机型：4 个档案 `aircraft/profiles/{boeing_737_800,f16_fighting_falcon,flyruler_evtol,fr_quad}.toml`。
- 详细源码级文档见 [`toolkit/fly-ruler-viz/DOCUMENTATION.md`](fly-ruler-viz/DOCUMENTATION.md)。

## 如何运行

所有命令以 `toolkit/fly-ruler-viz/justfile` 为事实源；进入该目录后先跑 `just --list`（当前列出 25 个 recipe，已实测通过）。`justfile:3` 把引擎固定为 `godot := "/usr/bin/godot-mono"`，因此要求本机存在 `/usr/bin/godot-mono`。

| 目的 | 命令（在 `toolkit/fly-ruler-viz/` 下执行） |
| --- | --- |
| 查看全部 recipe | `just --list` 或 `just default` |
| 确认引擎版本 | `just setup`（`/usr/bin/godot-mono --version`） |
| 打开编辑器 | `just editor`（`godot --editor --path .`） |
| 直接运行应用 | `just run`（`godot --path .`） |
| 格式化 GDScript | `just fmt`（`uvx --from gdtoolkit gdformat features tests`） |
| 检查格式 | `just check-format`（`gdformat --check features tests`） |
| 导入/静态检查 | `just check`（`godot --headless --path . --editor --quit-after 2`） |
| 无头回归 | `just test`（依次跑 `tests/test_runner.gd` 与 `tests/runtime_settings_test.gd`） |
| 截图回归 | `just visual-test`、`just visual-hud-test`、`just visual-quad-test`（最后一步跑 `tests/material_lab_capture.gd`）、`just visual-aircraft-profile-test`、`just visual-multiplayer-test`、`just visual-ground-test`、`just visual-landscape-test`、`just visual-render-pipeline-test`；产物落在 `artifacts/visual/` |
| 渲染生命周期回归 | `just test-render-lifecycle`（`GODOT4_BIN=... tools/check_visual_render_shutdown.sh`） |
| 提交前门禁 | `just pre-commit`（= `check-format check test`） |
| 生成 addon | `just install-addon PROFILE="debug"`（调用 `packages/fly_ruler_proto/bindings/godot/scripts/install_addon.sh`） |
| 重建模型/植被资产 | `just build-quad-model <源文件>`、`build-737-model <源>`、`build-f16-model <源>`、`build-evtol-model <源>`、`build-vegetation-assets <simple_nature 源目录>`（需 `blender`） |

从根仓执行时，对应入口是 `just check-viz-sensitive`、`just test-viz-sensitive`、`just build-viz-sensitive`；注意 `just check` / `just test` 这些默认目标**不包含** Godot 可视化验证。

## 目录结构

| 路径 | 职责 | 实际内容 |
| --- | --- | --- |
| `fly-ruler-viz/features/` | 应用本体（core 应用）：飞行器、运行时快照、配置、UI/HUD、渲染、相机、环境 | 62 个 `.gd`，5668 行；子目录 `aircraft/`、`camera/`、`environment/`、`runtime/`、`settings/`、`ui/`（含 `ui/instruments/`）、`visual/`（含 `environments/`、`profiles/`），另有 `.tscn`/`.tres`/`.gdshader` |
| `fly-ruler-viz/addons/` | 引擎扩展：proto 数据接入 GDExtension 与第三方相机插件 | `fly_ruler_proto/`（**全部由 `just install-addon` 生成、未纳入版本管理**：369MB `libfly_ruler_proto_godot.so`、`manifest.json`、`README.md`、`fly_ruler_runtime_example.gd`、`web/`；`.so` 另被根 `.gitignore:5` 的 `*.so` 忽略）与 `phantom_camera/`（vendored 第三方，v0.11.0.2，22 个 `.gd`，8727 行） |
| `fly-ruler-viz/aircraft/` | Godot 侧机型档案（TOML） | `profiles/` 下 4 个 TOML：`boeing_737_800.toml`、`f16_fighting_falcon.toml`、`flyruler_evtol.toml`、`fr_quad.toml` |
| `fly-ruler-viz/assets/` | 运行时美术与字体资源（45MB，Git LFS 管理） | `environment/`（`ASSET_LICENSES.md`、`hdris/` 3 个 2K HDR、`materials/` asphalt/grass/soil 的 albedo+arm+normal 与 3 个 `.tres`、`vegetation/simple_nature.glb`）、`fonts/`（Noto Sans / Noto Sans Mono） |
| `fly-ruler-viz/models/` | 飞行器模型资产（801MB） | `airliners/boeing_737_800/`、`evtol/flyruler_evtol/`、`fighters/f16_fighting_falcon/`（各含 `*_optimized.glb` 与 `README.md`）、`quad/`（`quad.fbx` 源 + `quad_optimized.glb`）、`legacy/`（`747.fbx`、`F-16.fbx`、`x57.fbx`）、`README.md` |
| `fly-ruler-viz/scenes/` | 主场景与固定 UI 结构声明 | 仅 `main.tscn`（约 15KB，`run/main_scene` 指向它） |
| `fly-ruler-viz/tests/` | 无头回归与截图入口 | `test_runner.gd`（1475 行）、`visual_capture.gd`（501）、`runtime_settings_test.gd`（153）、`material_lab_capture.gd`（25） |
| `fly-ruler-viz/examples/` | 外部数据源 demo | `client_example.py`（多机 Python 客户端示例） |
| `fly-ruler-viz/data/` | 预留的运行期数据目录 | 当前为空目录（0 文件） |
| `fly-ruler-viz/artifacts/` | 截图产物（145MB，构建产物，不应提交） | `visual/` 下 9 类共 135 张 PNG：`aircraft_profiles/`(35)、`vulkan/`(43)、`landscape/`(14)、`hud_layout/`(7)、`render_pipeline/`(7)、`debug/`(6)、`multiplayer/`(4)、`phase_a/`(17)、`showroom/`(2) |
| `fly-ruler-viz/tools/` | 离线资产构建与审计脚本（不在运行时执行） | 8 个 Python（`export_737_asset.py`、`export_f16_asset.py`、`export_evtol_asset.py`、`optimize_quad_asset.py`、`build_vegetation_assets.py`、`audit_737_asset.py`、`audit_f16_asset.py`、`audit_quad_asset.py`）+ `check_visual_render_shutdown.sh` |
| `fly-ruler-viz/project.godot`、`justfile` | 工程配置与命令事实源 | Godot 4.7 / Forward+ / Jolt、输入映射、渲染选项；25 个 recipe |

## 约束（来自 `toolkit/fly-ruler-viz/AGENTS.md`）

- **必须**：Godot 4.7、Forward+、Jolt 与严格类型 GDScript；复用 fly_ruler_proto addon。
- **禁止**：重新引入 C#/Mono 平行实现，或复制 protobuf/UDP/session kernel。
- **必须**：Godot 主线程只更新 scene/UI；网络数据通过明确线程边界和 snapshot 传递。
- **必须**：NED/FRD 坐标、quaternion 顺序和单位转换集中维护并有测试。
- **必须**：固定 UI 结构在 `.tscn` 声明，GDScript 仅动态创建运行时数量不定的节点。
- **禁止**：提交 `.godot/`、构建产物或生成 addon；大模型/纹理遵守 Git LFS。

## 相关文档

- [`toolkit/fly-ruler-viz/DOCUMENTATION.md`](fly-ruler-viz/DOCUMENTATION.md) —— 逐文件 API 说明、模块清单、demo 用法与中文注释缺口清单。
- `toolkit/fly-ruler-viz/AGENTS.md` —— 子仓规范（本目录命令与边界的事实源）。
- `docs/guide/components/proto.md:32` —— proto 与 Godot `FlyRulerRuntime` 节点的关系说明。
- `docs/start/installation.md#从源码工作区安装` —— viz 子模块的初始化方式。

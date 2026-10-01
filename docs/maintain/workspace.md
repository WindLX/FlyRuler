# 工作区与源码导航

主仓管理四件套、RL、四模型、正式文档和 Itemark。proto、PX4、fly_stick、viz 保留独立子模块。修改先读最近 AGENTS。

## 布局与职责

| 路径 | 回答的问题 |
| --- | --- |
| `packages/fly_ruler/python/fly_ruler_core/` | 声明、编译、生成与执行 |
| `packages/fly_ruler/python/fly_ruler_std/` | 标准能力、分析与记录 |
| `packages/fly_ruler/rust/` | Rust 模型、IR、编译器与 FFI |
| `packages/fly_ruler/graph/`、`plot/` | 拓扑和结果浏览 |
| `packages/fly_ruler/tests/core/`、`std/` | 语义与工程回归 |
| `packages/fly_ruler/examples/core/`、`std/` | 内部窄能力用法 |
| `packages/fly_ruler_rl/` | RL 环境、算法与实验 |
| `models/fr_quad`、`fr_gtm`、`fr_f16`、`fr_evtol` | 模型参数、结构、回归 |
| `packages/fly_ruler_proto`、`fly_ruler_px4`、`fly_stick` | 通信与硬件 SDK |
| `toolkit/fly-ruler-viz/` | 场景、HUD 与渲染 |
| `docs/` | 正式说明与教学源 |
| `itemark-records/` | 事实、术语、工作接续 |
| `archive/legacy-docs/` | 原记录、原路径、附件 |

十仓原历史非 squash 导入，旧目录及 ignored 数据保留在外部备份；不再靠十个 gitlink 管紧密耦合源码。

## 依赖与命令

根 workspace 唯一 uv.lock，共享根 .venv；RL 与模型是显式成员。默认四件套，JAX、模型、RL 用 extras。硬件本地来源移出主解析图，SDK 保留环境与独立 Cargo 项目。

先 just setup-dev 建立开发环境，再 just --list 选择窄检查。运行入口沿用环境，不隐式删装依赖；需要改变能力选择时明确 setup 或 uv sync。core strict mypy 与 std 现有类型边界分开维护；合并不能降严。CasADi 的第三方类型边界保留之前的检查语义，后续完善独立跟踪。

根 `check-packages`、`check-models`、`check-toolkit`、`check-docs` 按逻辑分组。SDK/Godot/HITL 前提明确；分组检查可能需独立子模块，默认安装无需初始化它们。

## 怎样修改或扩展

1. 确认职责、单位、shape、时序和公开接口。
2. 用 work 定目标与验收，读 AGENTS 和 justfile。
3. 行为变化先有真实回归，改最小层；数学能力给推导与来源。
4. 先窄检查，再适用分组，准确记录失败和未运行项。
5. 同步 API、.pyi、下游与文档，work 更新证据和下一步。
6. 提交用 `类型(范围): 中文说明`，如 `fix(std): 修复完整路径回读`。

使用、架构、参考、实现承担不同深度；从文档导航进入模块，确认调用与依赖，不靠全仓扫读猜接口。

## 生成物与发行

Graph/Plot 从干净 staging 构建，前端和运行依赖随工具进入 wheel。fly-ruler 保留导入、原生模块名、类型声明、py.typed 与模板。

viz 的 addon 为安装生成物，不追踪，本机保留。资产来源许可证继续留 viz，大模型与纹理 Git LFS 管理。PyPI、其他平台、瘦身、proto 拆包另建 work。

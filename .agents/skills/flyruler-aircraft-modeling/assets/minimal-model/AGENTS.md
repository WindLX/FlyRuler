# __MODEL_TITLE__ Model

模型专有物理、装配与路径化使用接口；数值内核复用 FlyRuler core/std。

## 事实源与入口

- **约定**：命令以本仓 `just --list` 为准；依赖从本仓解析，默认使用已发布 SDK 与独立环境。
- `README.md` —— 坐标、通道、职责与示例
- `src/__MODEL_PACKAGE__/layout.py`、`init.py` —— 可重定位路径、物理初态与观测接口

## 本目录特有边界

- **必须**：保持 NED/FRD、SI 与 scalar-first BODY→NED quaternion；根 y 的通道顺序见 layout.py。
- **必须**：局部物理配置归对应 components/ 模块，system.py 只装配；诊断用 effects，不重复导出状态或命令。
- **约定**：新增资源、配平或外部协议时按真实职责增加模块，不生成空占位层。

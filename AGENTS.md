# FlyRuler 工作区指南

## 项目用途

FlyRuler 是飞行器建模、仿真、控制与可视化的多仓工作区。根仓只组织 `packages/`、`models/`、`toolkit/` 和文档子模块；业务实现与提交均在对应 Git 项目内完成。架构说明见 `fly_ruler_docs/docs/dev/architecture.md`。

## 工具链与验证

- 修改项目前先进入其目录运行 `just --list`，以该项目 justfile 为命令事实源。
- recipe 统一使用 kebab-case 与“动作优先”命名：`check-python`、`test-rust`、`build-web`、`dev-server`；通用入口保持 `setup`、`fmt`、`check`、`test`、`build`、`pre-commit`。
- 初始化子模块：`just bootstrap`。
- 规则校验：`just check-agents`。
- 分组检查：`just check-packages`、`just check-models`、`just check-toolkit`、`just check-docs`。
- 分组测试：`just test-packages`、`just test-models`、`just test-toolkit`、`just test-docs`。
- 常规交付：先运行最窄相关测试，再运行项目级 `just check`、`just test`，优先以 `just pre-commit` 收尾。Godot、HITL 和跨平台 native build 使用显式环境目标。

## 本项目约束

- 修改前读取最近作用域的 `AGENTS.md`；更深目录规则优先。
- 不得声称未运行的验证已通过；失败需报告命令、失败项及其与本次修改的关系。
- 一次性直线逻辑不提取私有 helper；单次函数仅用于公共 API、框架回调、边界隔离、复杂不变量或显著改善测试性。
- 普通业务代码不用 `getattr`、`hasattr`、monkey patch、动态属性探测或无类型 duck typing。
- Python 核心路径不用 `Any`；第三方无类型边界集中隔离并显式 `cast`，不用无说明的 `type: ignore`。
- 不添加静默 fallback、兼容 shim、宽泛 `except Exception`、吞异常或临时 hack，除非任务明确要求兼容策略。
- 优先显式属性、`Protocol`、dataclass、`Literal`/`Enum` 与穷举分支，不用字符串驱动的隐式控制流替代类型设计。
- 保持最小修改范围，不覆盖用户脏改动；不手改生成文件或 vendored 依赖。
- 新行为必须有回归测试；公共 API、数值模型或协议变化必须同步下游与文档。
- 未经用户要求不创建分支、不提交、不推送。
- 编写 markdown 文档时，没有新段落时，不要因为行过宽而换行。
- Python type hint 请使用 3.12+，例如不要使用 Optional[T], 请使用 T | None。

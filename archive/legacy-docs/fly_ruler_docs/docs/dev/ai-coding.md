# AI Coding 协作指南

FlyRuler 使用每个 Git 项目根目录的 `AGENTS.md` 作为唯一编码规则源。Codex 会读取当前作用域内的说明；如果未来增加更深层 `AGENTS.md`，更具体的目录规则优先。 `CLAUDE.md` 只包含 `@AGENTS.md`，用于 Claude Code 兼容，不维护第二套规则。

## 规则、工具和文档的职责

| 载体        | 适合内容                                           |
| ----------- | -------------------------------------------------- |
| `AGENTS.md` | 每次修改都需要知道的项目边界、验证入口和正确性规则 |
| itemark 记录 | 可核实的事实、术语与工作事项，见[事实与术语库](/dev/itemark) |
| justfile/CI | 必须机械执行的格式、类型、测试、构建与生成检查     |
| design docs | 架构、协议、数值模型和重大设计的完整解释           |
| hooks       | 必须阻止的提交、生成文件或安全违规                 |
| skills      | 可复用但不是每次都要加载的专业工作流               |

`AGENTS.md` 是行为指导，不是强制机制。若一条要求必须始终满足，应把它落实到 justfile、CI、类型检查或 hook，而不是只依赖提示词。

## 何时添加规则

只有满足以下至少一项时才加入新规则：

- 同类错误已经重复出现；
- code review 多次纠正同一做法；
- 新成员无法从代码和工具配置中推断，但必须知道；
- 违反后会造成协议、数值、坐标系、生命周期或发布错误。

规则必须具体、可验证，并尽量指出对应命令或错误例子。已经由 Ruff、mypy、Clippy、TypeScript 或测试完全强制的普通风格，不在 `AGENTS.md` 重复讲解。

## 保持短地图

根说明控制在约 100 行，项目说明通常 30–60 行，硬上限 120 行。架构细节放 README 或 design docs；`AGENTS.md` 只说明项目用途、真实命令入口和少数不可推断约束。

每次发布或重大重构后审查说明文件：删除失效命令、旧路径、已删除模块和已经被工具完全强制的重复规则。检查为人工审查，仅需核对条目语法、行数上限与上级边界一致性。

## 单次函数的边界

不要为一次性直线逻辑提取只调用一次的私有 helper，例如：

```python
def _get_name(item: Item) -> str:
    return item.name
```

直接使用 `item.name` 更清楚。以下情况允许单次函数：

- 公共 API 或框架要求的 callback；
- 隔离第三方、FFI、I/O、序列化或线程边界；
- 封装复杂不变量或错误处理；
- 能显著改善独立测试性；
- 递归算法或模板渲染入口。

判断标准不是调用次数本身，而是函数是否隐藏了有意义的边界。

## 动态 Python 的边界

核心路径不用 `Any`、`getattr`、`hasattr`、monkey patch、无类型 duck typing 或无说明的 `type: ignore`。优先使用显式属性、`Protocol`、dataclass、`Literal`/`Enum` 和穷举分支。

第三方库确实没有类型时，把动态访问集中在单一 adapter/transport/FFI 模块，输入后立即转换成 typed 数据，并用显式 `cast` 标出边界。不要让不确定类型继续流入业务代码。

同样避免静默 fallback、兼容 shim、宽泛 `except Exception` 和吞异常。只有任务明确要求兼容策略时才实现，并为主路径、fallback 条件和失败诊断分别写测试。

## 验证阶梯

验证从窄到宽执行：

1. 运行直接相关的单测或单个案例；
2. 运行当前项目 `just check`；
3. 运行当前项目 `just test`；
4. 有构建产物时运行 `just build`；
5. 交付前优先运行 `just pre-commit`；
6. 跨项目变化再运行根目录分组目标。

不能声称未执行的命令已经通过。验证失败时报告完整命令、失败项、是否由本次修改导致，以及环境缺口。Godot、HITL、Windows cross-build 等环境敏感验证使用显式目标。

## just recipe 命名

所有 recipe 使用 kebab-case，并采用“动作优先”顺序：`check-python`、`test-rust`、`build-web`、`dev-server`。每个独立项目保留 `setup`、`fmt`、`check`、`test` 和 `pre-commit` 作为稳定入口；有发布产物时提供 `build`。局部命令使用 `test-one <path>`，语言或目标作为动作后的限定词，不再使用 `py-check`、`rust-test`、`test-single`、`lint` 或 `typecheck` 这类另一套顺序。

## 参考

- [OpenAI：Unrolling the Codex agent loop](https://openai.com/index/unrolling-the-codex-agent-loop/)
- [OpenAI：Harness engineering](https://openai.com/index/harness-engineering/)
- [Claude Code memory](https://code.claude.com/docs/en/memory)

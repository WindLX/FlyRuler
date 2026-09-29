# 事实与术语库（Itemark）

FlyRuler 用 Itemark 记录仓库事实、术语和今后的工作事项。记录文件落在根目录 `itemark/items/`，类型与域声明在根 `itemark.toml`。这份文档只讲**怎么记**：粒度、来源写法和域归属。

## 为什么用记录库

`AGENTS.md` 回答"改代码时必须遵守什么"，是行为约束；Itemark 回答"仓库里已经成立的事实是什么"，是可核实断言。两者不重叠：

| 载体        | 适合内容                                             |
| ----------- | ---------------------------------------------------- |
| `AGENTS.md` | 必须/禁止/默认的编码边界，验证入口，不可推断的约定    |
| itemark 记录 | 常量与单位、坐标系与符号约定、协议字段、ABI 形状、路径语义、术语定义 |
| design docs | 架构、算法推导与重大设计的完整解释                    |
| justfile/CI | 机械执行的格式、类型、测试与构建检查                  |

判据：能写成"某项东西就是这样，且有地方可以核对"的内容进 Itemark；能写成"做某事时必须这样做"的内容留在 `AGENTS.md`。已经由 Ruff、mypy、Clippy、TypeScript 完全强制的风格，两边都不写。

## 域（group）

`--group` 取根 `itemark.toml` 声明的 14 个域，按子仓/子系统划分：

| 域          | 覆盖范围                                                  |
| ----------- | --------------------------------------------------------- |
| `workspace` | 跨仓规则、子模块布局、根 justfile、文档站与仓库级约定     |
| `core`      | `packages/fly_ruler_core`：IR、compiler、FFI、DSL、codegen |
| `std`       | `packages/fly_ruler_std`：Block、libs、配平、线性化、runtime |
| `rl`        | `packages/fly_ruler_rl`：RL 环境包装与 JAX 算法组件        |
| `proto`     | `packages/fly_ruler_proto`：protobuf wire schema 与 UDP 协议 |
| `px4`       | `packages/fly_ruler_px4`：MAVLink transport 与 HIL        |
| `stick`     | `packages/fly_stick`：evdev 操纵杆输入                    |
| `quad`      | `models/fr_quad`：四旋翼六自由度模型                      |
| `gtm`       | `models/fr_gtm`：NASA Generic Transport Model             |
| `f16`       | `models/fr_f16`：HIFI F-16                                |
| `evtol`     | `models/fr_evtol`：eVTOL 六自由度模型                     |
| `plot`      | `toolkit/fly_ruler_plot`：Parquet 数据浏览器              |
| `graph`     | `toolkit/fly_ruler_graph`：编译产物拓扑浏览器             |
| `docs`      | `fly_ruler_docs`：文档站自身的事实（路由、构建、侧边栏）   |

归属规则：一条记录只进一个域，取**定义该事实的子仓**；跨仓成立、对多个子仓同时有效的约定进 `workspace`。术语按首次定义它的域归属，其他域用 `aliases` 指向同一条记录。

## 记录类型

### fact —— 有来源的可核实断言

| 字段          | 取值                                                     |
| ------------- | -------------------------------------------------------- |
| `title`       | 必填，名词短语，可被搜索到（如"body 坐标系约定"）        |
| `source`      | 必填，见下方来源写法                                     |
| `source_kind` | 必填，`源码` / `配置` / `实测` / `官方` / `待核`         |
| `verification`| 必填，`unverified` / `verified` / `disputed`             |

正文 `## 事实陈述` 写 1 条断言，一句话说清"什么就是什么"，带上具体数值、单位或标识符。例：

```
## 事实陈述
四元数使用 scalar-first 顺序 `[w, x, y, z]`，表示 body 相对 NED 的旋转，在 core 中声明为 SO3 state。
```

粒度三条红线：

- **一条记录一个断言**。同一段文档里讲的两件事分成两条，宁可多记也不要把可核与待核混在一条里。
- **写可验证的具体值**，不写程度副词。禁止"应该"、"尽量"、"大概"、"最好"、"也许"，这类措辞说明该写进 `AGENTS.md` 或者根本不该立项。
- **不复制文档段落、不复制代码实现**。记录是索引到来源的断言，正文只留结论；推导和完整解释留在 design docs，用 `source` 指过去。

### term —— 需要简明定义的术语

| 字段     | 取值                                          |
| -------- | --------------------------------------------- |
| `title`  | 必填，术语本身                                |
| `aliases`| 可选，同义写法用 `,` 或 `、` 分隔             |
| `source` | 可选，定义出自哪份文档或哪个符号              |

正文 `## 定义` 只写一句。定义解释"它是什么"，不写"它怎么实现"；实现细节属于 `fact`。同一概念只保留一条记录，发现重复时用 `itemark update` 补别名并 `itemark drop` 冗余的那条。

### work —— 今后的开发工作事项

沿用 starter 的字段：`title`、`status`（`todo` / `in_progress` / `blocked` / `done`）、`completion_note`、`completion_evidence`。正文写 `## 目标` 与 `## 验收`，进展追加到 `## 进展`。

工作事项从立项起就进 Itemark；`BUG_TRACKER.md`、`ROADMAP.md` 和实验报告是历史产物，保持原状，不迁移也不新增。

## 来源写法

`source` 必须能被下一个读者直接找到，按来源类型选一种：

- **源码/配置**：仓库相对路径加行号，如 `packages/fly_ruler_core/python/fly_ruler_core/ir.py:120`。
- **文档**：仓库相对路径，如 `fly_ruler_docs/docs/dev/architecture.md`。
- **外部官方资料**：加 `官方:` 前缀并写清资料名，如 `官方: NASA TP-1538`。
- **网络**：完整 `http(s)://` 链接。
- **实测**：写产生该数值的命令与 commit，如 `实测: just test-rust-one quad_rotor @ 31616a7`。

一行只写一个来源。多个来源用分号分隔，并按可信度从高到低排列。

`source_kind` 的判定：

| 值     | 何时使用                                     |
| ------ | -------------------------------------------- |
| `源码` | 断言直接读自实现代码                         |
| `配置` | 断言来自 toml / justfile / pyproject 等配置   |
| `实测` | 断言由运行命令或测试的实际输出确认           |
| `官方` | 断言来自上游规范、标准或厂商资料             |
| `待核` | 来源尚未落实，此时 `verification` 必须是 `unverified` |

`verification` 只在有人**实际核对过来源**后才置为 `verified`；来源之间互相冲突时置 `disputed` 并在正文写清冲突点。

## 操作流程

新增前先查重，避免同义记录堆积：

```bash
itemark search "坐标系"                 # 按关键词搜索已有记录
itemark list --group std --kind term    # 列出某域某类型的全部记录
itemark add --kind fact --group quad \
  --title "body 坐标系约定" \
  --set source="models/fr_quad/fly_ruler_quad/model.py:42" \
  --set source_kind="源码" \
  --set verification="verified"
```

补充与纠错用 `itemark update <ID>`，正文用 `itemark show <ID>` 查看，归档不再成立的记录用 `itemark archive <ID>`，合并重复项用 `itemark merge`。写完后用 `itemark check` 校验必填字段与章节，用 `itemark summary` 看各域覆盖情况。

记录维护是人工操作，不引入 lint 工具，也不自动生成记录。

## 提取范围与优先级

提取以子仓为单位推进，每个域先覆盖四类必收内容，再补细节：

1. **坐标与单位约定**：坐标系定义、轴向、角度与 SI 转换、四元数顺序。
2. **数值常量与物理参数**：表格维度、参考状态、配平点、积分器默认值。
3. **接口与契约**：公共 API 形状、依赖方向、wire schema 字段与协议语义。
4. **术语**：文档和代码里反复出现、但只有内部人才知道含义的词。

`experiments/` 与 Godot 可视化应用暂不提取；它们的事实随实验配置演进，稳定性不足以立长期记录。

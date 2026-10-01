# 事实与术语库（Itemark）

FlyRuler 用 Itemark 记录**架构级事实**、**术语**和今后的工作事项。记录文件落在根目录 `itemark-records/items/`，类型与域声明在根 `itemark.toml`。这份文档只讲**怎么记**：粒度、来源写法和域归属。

## 唯一判据

一条记录只有满足这个问句才立：

> **一个新人读完这条，是否更懂这个系统是怎么组织的？**

答"否"就不记。代码、配置、测试本身就是它们自己的事实源；凡是能从代码里直接读出来的东西（常量、字段、枚举、函数签名、单个分支），写进 Itemark 只是重复。

| 记录                                 | 不记录                                   |
| ------------------------------------ | ---------------------------------------- |
| 分层与依赖方向                       | 函数签名、参数顺序                       |
| 数据流与模块边界（谁消费谁）         | 常量数值、魔数                           |
| 唯一事实源（schema、路径、artifact） | 字段列表、枚举取值                       |
| 跨仓强制约定（坐标、单位、四元数、时间） | 单个实现分支、错误码字符串               |
| 编译/运行管线的阶段与产物契约        | 行号级行为、单测断言值                   |
| 扩展点与非目标                       | 某个模型的维度、某个 justfile recipe     |

反面例子：`DType 只有 Float 与 Bool`、`重力加速度取 9.80665`、`某模型编译产物维度 n_x=17` —— 这些都能从代码直接读到，读者不会因此更懂系统。

## 载体分工

| 载体        | 适合内容                                       |
| ----------- | ---------------------------------------------- |
| `AGENTS.md` | 改代码时必须遵守的行为约束和验证入口           |
| itemark 记录 | 系统架构事实、术语定义、工作事项               |
| design docs / 源码 | 完整解释与实现细节；记录只引用，不复制   |
| justfile/CI | 机械执行的格式、类型、测试与构建检查           |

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

### fact —— 架构事实

| 字段          | 取值                                                     |
| ------------- | -------------------------------------------------------- |
| `title`       | 必填，名词短语，可被搜索到（如"core 依赖方向"）          |
| `source`      | 必填，见下方来源写法                                     |
| `source_kind` | 必填，`源码` / `配置` / `实测` / `官方` / `待核`         |
| `verification`| 必填，`unverified` / `verified` / `disputed`             |

正文 `## 事实陈述` 写一条**结构性断言**，通常 2–4 句，回答"这部分由什么组成、边界在哪、和谁通过什么交互"。允许点名关键标识符，但不做行号级描述。例：

```
## 事实陈述
FlyRuler 采用 Signal-first 编译架构：Python DSL 只声明拓扑与连接，物理语义在编译期
lower 成扁平 Signal 向量与执行计划，运行时不再解释 Python 对象。NumPy、CasADi、JAX
三个后端消费同一份执行计划，因此物理语义与离散状态更新在各后端一致。
```

```
## 事实陈述
实时链路与离线链路分离：实时状态流由 fly_ruler_proto 提供；fly_ruler_plot 只读
Recorder 落盘的 Parquet，fly_ruler_graph 只读编译 artifact 中的 system_ir.json。
因此在线监控、会话回放与模型仿真结果检查是三条独立通道。
```

规模红线：**每个域 3–8 条**。全库目标 60–90 条。够不上这个层级的细节一律不记。

### term —— 术语

| 字段     | 取值                                          |
| -------- | --------------------------------------------- |
| `title`  | 必填，术语本身                                |
| `aliases`| 可选，同义写法用 `,` 或 `、` 分隔             |
| `source` | 可选，定义出自哪份文档或哪个符号              |

正文 `## 定义` 只写一句，解释"它是什么"。只收**读代码或文档时绕不过去、且项目特有**的词（如 Signal、SystemIr、CompiledModel、artifact）；不收包名、配置键、内部结构名。全库目标 10–25 条：项目特有术语本来就比事实稀少，守缺勿凑，找不到就留空。

### work —— 今后的开发工作事项

沿用 starter 的字段：`title`、`status`（`todo` / `in_progress` / `blocked` / `done`）、`completion_note`、`completion_evidence`。正文写 `## 目标` 与 `## 验收`，进展追加到 `## 进展`。

工作事项从立项起就进 Itemark；`BUG_TRACKER.md`、`ROADMAP.md` 和实验报告是历史产物，保持原状，不迁移也不新增。

## 来源写法

`source` 必须能被下一个读者直接找到，按来源类型选一种：

- **源码/配置**：仓库相对路径加行号，如 `packages/fly_ruler_core/src/ffi/compiled.rs:496`。
- **文档**：仓库相对路径，如 `fly_ruler_docs/docs/dev/architecture.md:30-44`。
- **外部官方资料**：加 `官方:` 前缀并写清资料名，如 `官方: NASA TP-1538`。
- **网络**：完整 `http(s)://` 链接。
- **实测**：写产生该数值的命令与 commit，如 `实测: just test-rust @ 31616a7`。

一行只写一个来源。多个来源用分号分隔，并按可信度从高到低排列。架构事实优先引用**最能体现该结构的位置**：设计文档对应章节，或核心入口文件。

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
itemark list --group core --kind fact   # 列出某域某类型的全部记录

cat > /tmp/body_core_dep.md <<'EOF'
## 事实陈述

core 内部按 model → ir → compiler → ffi 分层，依赖只能自上而下……
EOF

itemark add --kind fact --group core \
  --title "core 依赖方向" \
  --set source="packages/fly_ruler_core/src/ffi/compiled.rs:14-28" \
  --set source_kind="源码" \
  --set verification="verified" \
  --body /tmp/body_core_dep.md
```

**`--body` 文件必须自带分节标题**（fact 写 `## 事实陈述`，term 写 `## 定义`），否则记录会缺必填分节、`itemark check` 直接报错。补正文用 `itemark update <ID> --section "事实陈述=正文…"`——`update` 没有 `--body`。

补充与纠错用 `itemark update <ID>`，正文用 `itemark show <ID>` 查看，归档不再成立的记录用 `itemark archive <ID>`，合并重复项用 `itemark merge`。写完后用 `itemark check` 校验必填字段与章节，用 `itemark summary` 看各域覆盖情况。

记录维护是人工操作，不引入 lint 工具，也不自动生成记录。

## 提取范围

以子仓为单位推进，每个域按上面的判据挑 3–8 条最能解释该仓职责、边界和交互的事实，再补齐绕不过去的术语。

`experiments/` 与 Godot 可视化应用（`toolkit/fly-ruler-viz`）不提取。

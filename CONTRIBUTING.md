# 贡献与开发约定

这份文件说明在 FlyRuler 工作区里改动代码、文档和记录时遵循的规则。跨仓的强制约束在 [AGENTS.md](AGENTS.md)，各子仓的 `AGENTS.md` 只补充本地事实；命令一律以所在目录的 `just --list` 为准。

## 开发环境

```bash
just setup        # 基础 Python 包与开发依赖
just setup jax    # 额外安装 CPU JAX
just setup-dev    # 共享包、模型、CPU JAX、工具与文档开发依赖
```

提交前运行 `just pre-commit`：它聚合共享包、eVTOL 模型、工具和文档的检查与测试；需要格式化时先运行 `just fmt`。改动范围窄时先跑对应分组，例如 `just check-packages`、`just test-packages`。SDK 独立环境使用 `just check-sdk/test-sdk`；quad、F16、GTM 在各自仓库执行 `just pre-commit`；完整文档检查还需要 quad/F16/GTM/proto/fly_stick 的文档源码。根与 fly_ruler 的命令平铺并逐项写中文说明，标准与分组入口显示在 `just --list` 中；单组件命令以其目录的 justfile 为准。报告验证结果时写实际运行过的命令与结果，未运行的项单独列出。

### 测试编译成本与隔离

GTM/F16 的系统测试用模块级 fixture 复用相同配置的编译模型，每项测试独立创建状态、输入和参数；改变 atmosphere、发动机滞后或 full-scale 构型的测试仍单独构图。cubic 跨后端轨迹共用一次 NumPy 对照；native 从相同构型已编译的 CasADi 模型转换。复用仅在当前 pytest 进程内生效，不跨运行保存测试结果，也不缩减数值断言或后端覆盖。

GTM 全套仍按文件隔离进程，以释放大型 JAX/native 图占用的内存；不要直接把全套改为同进程或无界并行。需要定位慢项时，在对应模型目录运行 `uv run pytest <path> --durations=20`；日常窄入口为 `just test-one <path>`。根 `test-docs` 依赖 `check-docs` 与运行时门禁，`just pre-commit` 的同一次调用只执行一次文档静态检查、生产构建和 API 漂移；独立 `just test-docs` 仍运行完整覆盖。文档目录内的 `just test` 保持独立完整入口。

## 代码约定

- Python 使用 3.12+ 类型语法；核心路径不使用 `Any`，第三方无类型边界集中并显式转换。
- 业务代码不使用 `getattr`、`hasattr`、monkey patch 或静默 fallback；优先使用显式属性、`Protocol`、dataclass 与 `Literal`/`Enum`。
- 核心数学与物理算法写清推导依据，推导同时进入正式文档。
- Python 声明层、`.pyi` 声明、Rust 实现和文档必须同步修改；公共 API、CLI、模型布局和协议变化属于必须同步的范围。

### Python 数据对象

数据对象的选型、校验、可变性与持久化遵循 [Python 数据对象规范](docs/dev/python-data-models.md)：领域数据默认使用标准库 dataclass，需要结构化外部输入解析时使用 Pydantic；领域不变量由领域对象维护，不为形式统一复制容器。

### Python 公开接口

命名、辅助代码位置、`__all__` 声明与注释深度遵循 [Python 模块、命名与注释规范](docs/dev/python-module-conventions.md)。同一功能包内使用单点相对引用，跨子包、子系统和发行包使用绝对引用；公开入口显式声明静态 `__all__`，放在 import 后、主体定义前；私有实现文件不声明导出。没有用户调用场景的内部 module 不因包含可复用类就成为公开接口。

std 功能包在 `__init__.py` 声明公开面，独立模块在本文件声明；std、blocks、libs、runtime 根只作导航命名空间。core 支持的子模块可以独立声明公开面，不要求聚合到包根。一个概念只保留一个推荐的公开导入路径；core 用户代码统一使用 `import fly_ruler_core as fr`，声明直接使用 `fr.xxx`，各执行阶段保留命名空间，内部实现仍从所属模块导入；仅在确有对象导出时声明非空 `__all__`；没有导出的模块、内部包与纯导航包不写空列表。纯内部包使用私有实现子模块，导航包由生成器索引具有公开导出的子模块。

公开类只展示本项目声明的公开成员及适用的运算符；继承自第三方库的接口以第三方契约为准。用户构造入口展示支持的签名，编译器返回模型展示字段与方法；内置目标使用公开路径说明，编译器展示可调用重载及目标对应的返回类型。公共协议、回调、类型别名和返回结构也是支持的接口，示例覆盖可以采用类型契约验证。调整公开面时同步导出声明、API 生成结果、调用者和回归；生成结果漂移通过临时生成、格式化后直接比较内容检查，不依赖文件的 Git 状态。

## 文档规范

文档站位于 `docs/`，按阅读任务组织：`docs/start/` 面向首次使用，`docs/guide/` 解释建模与仿真，`docs/examples/` 给出可复现的案例，`docs/reference/` 用来查词和查错；开发者手册 `docs/dev/` 说明分层与扩展方式，API 参考 `docs/api/` 给出公开接口的完整定义。写作遵循这些规则：

- 用完整句子先给结论再给细节，一段话说清一件事；表格只承载参数、shape、命令这类参考数据。
- 每页开头两到三句说明这页解决什么问题、读完能做什么。
- 术语先定义再使用；代码标识符和已确立的术语保留英文，其余正文用中文第二人称。新术语写进 `docs/reference/index.md`，项目级术语同时在 Itemark 登记 `term` 记录。
- 正式正文不写文档完成状态、审阅范围或重写进度，这类信息归 `itemark-records/`。
- 接口说明覆盖输入输出、单位、shape、默认值、生命周期、错误行为、后端差异与示例；实现说明覆盖职责、数据流、原理、源码导航、扩展方式和验证入口。
- 组件的用法按任务归入指南，跨组件的可运行流程归入示例；按包查阅的概览指向主题正文。实现、扩展和验证保留在 `docs/dev/components/`，签名归 API 参考。

**一份原稿、一个教学源**：主仓组件的说明写在 `docs/` 里，教程、参考和 README 链接同一份内容而不复制长文。core/std 可运行教学代码统一放在 `packages/fly_ruler/examples/`，页面用 `<<< @/../packages/fly_ruler/examples/…` 引用其中的区域，示例测试和片段验证执行同一文件。独立子模块的文档事实源与转发规则由所属目录的 AGENTS 指向。历史材料归档到 `archive/legacy-docs/`，归档内容不进入导航、搜索、构建和示例执行。

`docs/api/` 下各包目录的模块页由 `just api`（即 `uv run fr-docs-dev gen-api`）从源码 docstring 静态解析生成，不手工编辑；参考内容的改动从源码 docstring 或生成器 `docs/src/fly_ruler_docs_tools/reference/generate.py` 入手。`docs/api/index.md` 是人工维护的导航入口，不属于生成器输出。新增页面必须在 `docs/.vitepress/navigation/` 的所属栏目登记一次，路由与 Markdown 文件路径一致。

文档站是 `docs/` 下独立的 uv + deno + pnpm 项目：Python 工具装在 `docs/src/fly_ruler_docs_tools/`（命令 `uv run fr-docs-dev`），Deno 门禁脚本在 `docs/scripts/`，站点依赖用 `pnpm` 管理。验证入口：

```bash
cd docs
just check        # 无浏览器门禁：格式、lint、类型、构建、链接、正文与注释缺口
just test         # 完整门禁：check 加图示裁切、教学脚本执行与生成结果漂移
just dev          # 本地热更新预览
```

`just check` 依次跑 `pnpm run format:check`、`deno fmt --check`、`deno task lint`、`deno task check`、`uv run ruff check`、`uv run mypy`、构建与四道内容门禁；`just test` 在此之上追加图示裁切（无头浏览器检查图示文字没有溢出节点）、教学脚本执行与生成结果漂移比对。链接门禁检查页面链接、锚点与 snippet 源文件，正文门禁检查正式正文的禁用词、修辞与残留的 RST 写法，API 与 docstring 门禁报告注释缺口，缺一个就失败，没有豁免清单。格式与行宽的最终判断仍由人工完成，`just fmt` 只做统一格式化。

单项排障入口是私有 recipe（`just _links`、`just _prose`、`just _diagrams`、`just _snippets`、`just _api`、`just _docstrings`、`just _drift`、`just _report`、`just _build`），它们不出现在 `just --list` 里；完整命令表与目录结构见 `docs/README.md`。远程 CI 按改动范围执行轻量检查：文档格式与站点构建、Python Ruff、Rust 格式、工具类型/lint 与快速回归；不安装完整仿真环境。生成器、API 漂移、教学脚本、模型数值和图示验收由本地 `just pre-commit` 完成。

阅读服务与维护命令分别使用 `fr-docs` 和 `fr-docs-dev`。前者随统一发行包服务内置网页；后者只在 `docs/` 独立工程内生成 API、运行教学源和执行文档检查。正式内容分为快速上手与指南、任务示例、API、术语和错误参照，教程直接引用 `packages/fly_ruler/examples/`。交付静态资源使用 `cd docs && just build`，运行包的缺资源检查不会代替内容和 API 漂移检查。

## 代码注释

公开面（`__all__` 里的名字、公开类的成员）都要有说明使用契约的 docstring；内部模块、类与函数也应说明职责和非显然语义，按复杂度决定深度。详细判据见 [Python 模块、命名与注释规范](docs/dev/python-module-conventions.md#注释解释契约与非显然之处)。API 参考按 Markdown 正文加英文小节关键字渲染，格式遵循这些规则：

- 第一行是一句话摘要，用中文，不超过 60 字，说明这个对象做什么。
- 小节关键字用 `Args:`、`Returns:`、`Raises:`、`Attributes:`、`Note:`、`Examples:`，小节正文用中文；生成页面的标题会译成「参数、返回、异常、属性、说明、示例」。
- `Args:` 列出的参数名与顺序必须和函数签名一致，参数说明写单位与取值范围这类实际约束。
- 不使用 RST 指令（`.. note::`）、Sphinx 字段（`:param:`）或 numpy 下划线风格；正文用 Markdown 列表与围栏代码。
- `Examples:` 里的代码要能被 `ast.parse` 解析，使用完整 FlyRuler path 和当前 runtime API。
- Rust 公开条目的 `///` 注释同样用中文，随 `cargo doc` 发布。

`just _report` 列出当前全部 API 与 docstring 缺口（只报告、不失败），`just check` 会拦住任何缺口。改完注释后用 `just api` 重新生成参考页，并用 `just _drift`（或含它的 `just test`）确认生成结果与源码一致。

## 提交与记录

- 提交标题使用 `类型(范围): 中文说明`，类型取 `feat`、`fix`、`docs`、`refactor`、`test`、`build`、`chore`、`perf`、`ci`、`revert`，范围写组件或工作区名称。
- 未经用户要求不创建分支、不提交、不推送；不覆盖工作区中已有的用户修改。
- 阶段性工作及时报告发现、下一步与结果；长任务记录计划、已完成事项、未决问题和被推翻的判断。
- 关键架构事实、术语索引和工作状态由 [Itemark](itemark-records/README.md) 管理，不再新增过程追踪文档。

## 发布

`fly-ruler` 的 Python wheel/sdist（包含 Graph/Plot 网页与 Graph Python CLI）由 `v*.*.*` tag 触发 `.github/workflows/build-wheels.yml` 发布，完整流程见 [RELEASING.md](RELEASING.md)。

- 版本号不手工改文件：在 `packages/fly_ruler` 用 `just set-version X.Y.Z` 一次写全部来源，`just version` 只读盘点，`just check` 会校验一致；根目录 `just check-versions` 汇总 fly-ruler、proto、fly_stick 三包。
- 发布前按 RELEASING.md 刷新锁文件并跑 `just check`、`just test` 与根分组校验；打 tag 与推送需要用户授权。
- 已发布的版本号不能修改，PyPI 不接受覆盖同名文件；发现缺陷时提升版本重新发布。

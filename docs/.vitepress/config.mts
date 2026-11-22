/**
 * VitePress 站点配置：路由、侧边栏、Markdown 扩展与主题接入。
 *
 * 职责：登记顶部导航与各分组侧边栏，挂接 KaTeX 数学公式与 Mermaid 围栏渲染，
 * 注入 `katex.min.css`，并把 `api/` 生成页按目录结构自动登记进侧边栏。
 * 用法：由 `just build` / `just dev`（内部调用 `pnpm docs:*`）经 VitePress 加载，
 * 不是命令行入口。
 * 退出码：本文件自身不产生退出码；配置或页面加载失败会让 VitePress 构建以非 0 退出。
 */

import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import katex from "katex";
import texmath from "markdown-it-texmath";
import { parse } from "smol-toml";
import { defineConfig, type DefaultTheme } from "vitepress";

/** 文档站根目录，用来定位 `api/` 生成页目录。 */
const docsRoot = fileURLToPath(new URL("..", import.meta.url));

/** 文档版本取统一发行的 project.version，不使用维护工具的独立版本。 */
const project = parse(
  readFileSync(join(docsRoot, "../packages/fly_ruler/pyproject.toml"), "utf8"),
).project;
if (
  typeof project !== "object" ||
  project === null ||
  !("version" in project) ||
  typeof project.version !== "string"
) {
  throw new Error("fly-ruler project.version must be a string");
}
const releaseVersion = project.version;

/**
 * 递归读取 `api/` 生成页目录，构造 VitePress 侧边栏条目。
 *
 * 参考页由 `uv run fr-docs-dev gen-api` 生成，导航按目录结构自动登记，避免公开面
 * 变化时手工维护导航项。目录里的 `index.md` 是本组概览，会插到组内最前；子目录递归
 * 成可展开分组，空分组不生成条目。
 *
 * @param routeBase 该目录对应的路由前缀，如 `/api/core`。
 * @param directory 对应的磁盘目录绝对路径。
 * @returns 侧边栏条目数组，排序与目录名一致。
 */
function apiSidebarItems(
  routeBase: string,
  directory: string,
): DefaultTheme.SidebarItem[] {
  const entries = readdirSync(directory, { withFileTypes: true }).sort((a, b) =>
    a.name.localeCompare(b.name),
  );
  const items: DefaultTheme.SidebarItem[] = [];
  for (const entry of entries) {
    if (entry.isDirectory()) {
      const children = apiSidebarItems(
        `${routeBase}/${entry.name}`,
        join(directory, entry.name),
      );
      if (children.length > 0)
        items.push({ text: entry.name, collapsed: false, items: children });
    } else if (entry.name.endsWith(".md") && entry.name !== "index.md") {
      items.push({
        text: entry.name.slice(0, -3),
        link: `${routeBase}/${entry.name.slice(0, -3)}`,
      });
    }
  }
  if (existsSync(join(directory, "index.md")))
    items.unshift({ text: "概述", link: `${routeBase}/` });
  return items;
}

/**
 * 按包名读取 `api/<packageDirectory>` 的生成页并构造侧边栏。
 *
 * @param packageDirectory `docs/api/` 下的包目录名，如 `core`。
 * @returns 该包的侧边栏条目；目录不存在时返回空数组，包尚未生成参考页也能加载配置。
 */
function apiSidebar(packageDirectory: string): DefaultTheme.SidebarItem[] {
  const directory = join(docsRoot, "api", packageDirectory);
  return existsSync(directory)
    ? apiSidebarItems(`/api/${packageDirectory}`, directory)
    : [];
}

/**
 * VitePress 站点配置对象。
 *
 * 由 `defineConfig` 做类型校验，`themeConfig` 里的导航与侧边栏条目是 `check_links.ts`
 * 判定孤儿页的事实源：页面必须在这里被字面登记。
 */
export default defineConfig({
  title: "FlyRuler",
  description: "飞行器建模、仿真、控制与可视化的 Python 工具链",
  lang: "zh-CN",
  // 维护者说明不进站点，避免出现在路由与搜索里。
  srcExclude: ["AGENTS.md", "README.md"],
  // 数学公式走 markdown-it-texmath + KaTeX；`mermaid` 围栏改写成 `<Mermaid>` 组件。
  markdown: {
    // 子模块正本按源码目录互链（`../01-architecture.md`、`assets/x.png`），壳页与本目录
    // 的相对层级一一对应；关掉 include 的 URL 重写，让它们按壳页解析，才不会既把链接
    // 指到 `srcDir` 之外判成死链，又把截图当成本仓外的资源丢掉。
    include: { rebaseRelativeUrls: false },
    config: (md) => {
      md.use(texmath, { engine: katex });
      const renderFence = md.renderer.rules.fence;
      if (renderFence === undefined)
        throw new Error(
          "VitePress 未注册 fence 渲染规则，无法挂接 Mermaid 围栏",
        );
      md.renderer.rules.fence = (tokens, idx, options, env, self) => {
        const token = tokens[idx];
        if (token.info.trim().toLowerCase() === "mermaid") {
          const graph = Buffer.from(token.content, "utf8").toString("base64");
          return `<Mermaid graph="${graph}" />\n`;
        }
        return renderFence(tokens, idx, options, env, self);
      };
    },
  },
  vue: {
    template: {
      compilerOptions: {
        // markdown-it-texmath 用 <eq>/<eqn> 包裹已渲染的 KaTeX HTML。
        isCustomElement: (tag: string) => tag === "eq" || tag === "eqn",
      },
    },
  },
  // KaTeX 样式表由站点自己托管在 `public/`，构建与预览都不依赖外链。
  head: [
    ["link", { rel: "stylesheet", href: "/katex.min.css" }],
    ["meta", { name: "fly-ruler-version", content: releaseVersion }],
  ],
  // 阅读入口按学习任务组织，开发者手册保持独立，侧边栏按路由前缀分组。
  themeConfig: {
    siteTitle: `FlyRuler v${releaseVersion}`,
    logo: "/fly_ruler.svg",
    search: { provider: "local" },
    nav: [
      { text: "快速上手", link: "/guide/quickstart" },
      { text: "深度指南", link: "/guide/" },
      { text: "示例", link: "/examples/" },
      { text: "API", link: "/api/" },
      {
        text: "参考",
        items: [
          { text: "术语表", link: "/guide/glossary" },
          {
            text: "错误与排障",
            link: "/errors/",
          },
        ],
      },
      { text: "开发者", link: "/dev/" },
    ],
    sidebar: {
      "/guide/": [
        {
          text: "开始使用",
          items: [
            { text: "能做什么", link: "/guide/" },
            { text: "安装", link: "/guide/installation" },
            { text: "快速上手", link: "/guide/quickstart" },
          ],
        },
        {
          text: "深度指南",
          items: [
            { text: "声明式建模", link: "/guide/concepts/modeling" },
            { text: "组合与连线", link: "/guide/components/core/01-declare" },
            { text: "运行与变量视图", link: "/guide/components/core/04-run" },
            {
              text: "混合状态与输出时序",
              link: "/guide/concepts/state-timing",
            },
            { text: "混合系统实作", link: "/guide/tutorials/hybrid-system" },
            { text: "记录与回读", link: "/guide/runtime/recording" },
            { text: "编译与后端", link: "/guide/concepts/compilation" },
            {
              text: "代码生成与产物",
              link: "/guide/components/core/05-codegen",
            },
          ],
        },
        {
          text: "组件",
          collapsed: false,
          items: [
            {
              text: "core",
              collapsed: false,
              items: [
                { text: "概览", link: "/guide/components/core" },
                {
                  text: "声明模型",
                  link: "/guide/components/core/01-declare",
                },
                {
                  text: "表达式与资源",
                  link: "/guide/components/core/02-expressions",
                },
                {
                  text: "PySignal 与数学算子",
                  link: "/guide/components/core/09-signal-math",
                },
                {
                  text: "编译与后端",
                  link: "/guide/components/core/03-compile",
                },
                {
                  text: "运行与变量视图",
                  link: "/guide/components/core/04-run",
                },
                {
                  text: "代码生成与产物",
                  link: "/guide/components/core/05-codegen",
                },
                { text: "扩展 core", link: "/guide/components/core/06-extend" },
                {
                  text: "用户算子与自定义导数",
                  link: "/guide/components/core/08-operators",
                },
                {
                  text: "声明预算与编译诊断",
                  link: "/guide/components/core/10-compilation-resources",
                },
                {
                  text: "排障",
                  link: "/guide/components/core/07-troubleshooting",
                },
              ],
            },
            {
              text: "std",
              collapsed: false,
              items: [
                { text: "概览", link: "/guide/components/std" },
                {
                  text: "标准块与配置",
                  link: "/guide/components/std/01-blocks",
                },
                {
                  text: "循环与调度",
                  link: "/guide/components/std/02-loops",
                },
                {
                  text: "记录与回读",
                  link: "/guide/components/std/03-record",
                },
                {
                  text: "物理与数学",
                  link: "/guide/components/std/04-physics",
                },
                {
                  text: "线性系统工具",
                  link: "/guide/components/std/05-linear",
                },
                {
                  text: "配平与线性化",
                  link: "/guide/components/std/06-analysis",
                },
                {
                  text: "编译模型的环境接口",
                  link: "/guide/components/std/08-env",
                },
                {
                  text: "排障",
                  link: "/guide/components/std/07-troubleshooting",
                },
              ],
            },
            { text: "ROS 2", link: "/guide/components/ros2" },
            { text: "graph", link: "/guide/components/graph" },
            {
              text: "plot",
              collapsed: false,
              items: [
                { text: "Python 绘图与交互", link: "/guide/components/plot" },
              ],
            },
            {
              text: "proto",
              collapsed: false,
              items: [
                { text: "概览", link: "/guide/components/proto" },
                {
                  text: "安装与准备",
                  link: "/guide/components/proto/01-install",
                },
                {
                  text: "五分钟跑通",
                  link: "/guide/components/proto/02-quickstart",
                },
                {
                  text: "控制台使用",
                  link: "/guide/components/proto/03-console",
                },
                {
                  text: "用 client 控制飞行",
                  link: "/guide/components/proto/04-control",
                },
                {
                  text: "遥测与图表",
                  link: "/guide/components/proto/05-telemetry",
                },
                {
                  text: "会话与回放",
                  link: "/guide/components/proto/06-sessions",
                },
                {
                  text: "排障",
                  link: "/guide/components/proto/07-troubleshooting",
                },
                {
                  text: "独立服务端",
                  link: "/guide/components/proto/08-standalone-server",
                },
              ],
            },
            {
              text: "fly_stick",
              collapsed: false,
              items: [
                { text: "概览", link: "/guide/components/fly_stick" },
                {
                  text: "安装",
                  link: "/guide/components/fly_stick/01-install",
                },
                {
                  text: "枚举设备",
                  link: "/guide/components/fly_stick/02-enumerate-devices",
                },
                {
                  text: "设备描述",
                  link: "/guide/components/fly_stick/03-device-description",
                },
                {
                  text: "设备池",
                  link: "/guide/components/fly_stick/04-device-pool",
                },
                {
                  text: "按键模式",
                  link: "/guide/components/fly_stick/05-button-modes",
                },
                {
                  text: "模型集成",
                  link: "/guide/components/fly_stick/06-model-integration",
                },
                {
                  text: "排障",
                  link: "/guide/components/fly_stick/07-troubleshooting",
                },
              ],
            },
            { text: "docs", link: "/guide/components/docs" },
          ],
        },
        {
          text: "模型",
          collapsed: false,
          items: [
            {
              text: "quad",
              collapsed: false,
              items: [
                { text: "概览", link: "/guide/components/quad" },
                {
                  text: "组装与配置",
                  link: "/guide/components/quad/01-build",
                },
                {
                  text: "初值、输入与参数",
                  link: "/guide/components/quad/02-state-input",
                },
                {
                  text: "推进与记录",
                  link: "/guide/components/quad/03-simulate",
                },
                {
                  text: "地面、风与扰动",
                  link: "/guide/components/quad/04-scenarios",
                },
                {
                  text: "配平、线性化与后端对比",
                  link: "/guide/components/quad/05-analysis",
                },
                {
                  text: "排障",
                  link: "/guide/components/quad/06-troubleshooting",
                },
              ],
            },
            {
              text: "gtm",
              collapsed: false,
              items: [
                { text: "概览", link: "/guide/components/gtm" },
                {
                  text: "尺度、构型与组装",
                  link: "/guide/components/gtm/01-build",
                },
                {
                  text: "初值、输入与参数",
                  link: "/guide/components/gtm/02-state-input",
                },
                {
                  text: "推进与记录",
                  link: "/guide/components/gtm/03-simulate",
                },
                {
                  text: "地面、风与扰动",
                  link: "/guide/components/gtm/04-scenarios",
                },
                {
                  text: "配平、线性化与后端对比",
                  link: "/guide/components/gtm/05-analysis",
                },
                {
                  text: "排障",
                  link: "/guide/components/gtm/06-troubleshooting",
                },
              ],
            },
            {
              text: "f16",
              collapsed: false,
              items: [
                { text: "概览", link: "/guide/components/f16" },
                {
                  text: "组装与编译",
                  link: "/guide/components/f16/01-build",
                },
                {
                  text: "初值、输入与参数",
                  link: "/guide/components/f16/02-state-input",
                },
                {
                  text: "推进与记录",
                  link: "/guide/components/f16/03-simulate",
                },
                {
                  text: "地面、风与扰动",
                  link: "/guide/components/f16/04-scenarios",
                },
                {
                  text: "配平、线性化与后端对比",
                  link: "/guide/components/f16/05-analysis",
                },
                {
                  text: "排障",
                  link: "/guide/components/f16/06-troubleshooting",
                },
              ],
            },
            {
              text: "evtol",
              collapsed: false,
              items: [
                { text: "概览", link: "/guide/components/evtol" },
                {
                  text: "组装与编译",
                  link: "/guide/components/evtol/01-build",
                },
                {
                  text: "初值、输入与参数",
                  link: "/guide/components/evtol/02-state-input",
                },
                {
                  text: "推进与记录",
                  link: "/guide/components/evtol/03-simulate",
                },
                {
                  text: "能力边界与扩展",
                  link: "/guide/components/evtol/04-boundaries",
                },
              ],
            },
          ],
        },
        {
          text: "参考",
          items: [{ text: "术语表", link: "/guide/glossary" }],
        },
      ],
      "/examples/": [
        {
          text: "示例",
          items: [
            { text: "按任务与难度选择", link: "/examples/" },
            { text: "一阶响应", link: "/guide/quickstart" },
            { text: "混合系统与记录", link: "/guide/tutorials/hybrid-system" },
          ],
        },
      ],
      "/errors/": [
        {
          text: "错误与诊断",
          items: [
            { text: "查找错误", link: "/errors/" },
            { text: "Python 稳定错误码", link: "/errors/python" },
            { text: "模型检查诊断", link: "/errors/model-checks" },
          ],
        },
      ],
      "/dev/": [
        {
          text: "开发者手册",
          items: [
            { text: "架构与分层", link: "/dev/" },
            { text: "Python 数据对象规范", link: "/dev/python-data-models" },
            {
              text: "Python 模块与注释规范",
              link: "/dev/python-module-conventions",
            },
          ],
        },
        {
          text: "组件",
          collapsed: false,
          items: [
            {
              text: "core",
              collapsed: false,
              items: [
                { text: "概览", link: "/dev/components/core" },
                {
                  text: "架构与分层",
                  link: "/dev/components/core/01-architecture",
                },
                {
                  text: "系统架构与阶段契约",
                  link: "/dev/components/core/19-system-architecture",
                },
                {
                  text: "声明与 IR",
                  link: "/dev/components/core/02-declaration-ir",
                  collapsed: false,
                  items: [
                    {
                      text: "上下文与实例构建",
                      link: "/dev/components/core/07-declaration-build",
                    },
                  ],
                },
                {
                  text: "编译与计划",
                  link: "/dev/components/core/03-compile-plan",
                  collapsed: false,
                  items: [
                    {
                      text: "检查、布局与执行计划",
                      link: "/dev/components/core/08-plan-pipeline",
                    },
                  ],
                },
                {
                  text: "后端与代码生成",
                  link: "/dev/components/core/04-backends-codegen",
                  collapsed: false,
                  items: [
                    {
                      text: "lowering 与生成链",
                      link: "/dev/components/core/09-backend-lowering",
                    },
                    {
                      text: "固定步长积分",
                      link: "/dev/components/core/18-integrator",
                    },
                  ],
                },
                {
                  text: "运行时与产物",
                  link: "/dev/components/core/05-runtime-artifacts",
                  collapsed: false,
                  items: [
                    {
                      text: "变量视图与运行 ABI",
                      link: "/dev/components/core/10-runtime-abi",
                    },
                    {
                      text: "产物与缓存生命周期",
                      link: "/dev/components/core/11-artifact-lifecycle",
                    },
                    {
                      text: "产物类型契约",
                      link: "/dev/components/core/20-artifact-contracts",
                    },
                  ],
                },
                {
                  text: "扩展 core",
                  link: "/dev/components/core/06-extending",
                  collapsed: false,
                  items: [
                    {
                      text: "诊断与开发验证",
                      link: "/dev/components/core/12-diagnostics-verification",
                    },
                    {
                      text: "插值性能基准",
                      link: "/dev/components/core/13-interpolation-benchmarks",
                    },
                    {
                      text: "用户算子的 IR 与后端绑定",
                      link: "/dev/components/core/14-operators",
                    },
                    {
                      text: "编译资源治理",
                      link: "/dev/components/core/15-compilation-resources",
                    },
                  ],
                },
              ],
            },
            {
              text: "std",
              collapsed: false,
              items: [
                { text: "概览", link: "/dev/components/std" },
                {
                  text: "架构与分层",
                  link: "/dev/components/std/01-architecture",
                },
                {
                  text: "块实现",
                  link: "/dev/components/std/02-blocks",
                  collapsed: false,
                  items: [
                    {
                      text: "配置与声明生命周期",
                      link: "/dev/components/std/09-block-lifecycle",
                    },
                    {
                      text: "物理与数值约定",
                      link: "/dev/components/std/10-physics-conventions",
                    },
                  ],
                },
                {
                  text: "运行时工具",
                  link: "/dev/components/std/03-runtime",
                  collapsed: false,
                  items: [
                    {
                      text: "环境包装",
                      link: "/dev/components/std/06-runtime-env",
                    },
                    {
                      text: "循环与任务",
                      link: "/dev/components/std/07-runtime-loop",
                    },
                    {
                      text: "记录器与 Parquet 布局",
                      link: "/dev/components/std/08-runtime-record",
                    },
                  ],
                },
                {
                  text: "库与求解器",
                  link: "/dev/components/std/04-libs-solvers",
                  collapsed: false,
                  items: [
                    {
                      text: "配平与线性化流程",
                      link: "/dev/components/std/11-working-point-solvers",
                    },
                  ],
                },
                {
                  text: "扩展 std",
                  link: "/dev/components/std/05-extending",
                },
              ],
            },
            { text: "ROS 2", link: "/dev/components/ros2" },
            { text: "graph", link: "/dev/components/graph" },
            {
              text: "plot",
              collapsed: false,
              items: [{ text: "架构与接口", link: "/dev/components/plot" }],
            },
            {
              text: "proto",
              collapsed: false,
              items: [
                { text: "概览", link: "/dev/components/proto" },
                {
                  text: "架构总览",
                  link: "/dev/components/proto/01-architecture",
                },
                {
                  text: "Python 绑定",
                  link: "/dev/components/proto/02-python-binding",
                },
                {
                  text: "控制台前端",
                  link: "/dev/components/proto/03-console-frontend",
                },
                {
                  text: "MSFS 绑定",
                  link: "/dev/components/proto/04-msfs-binding",
                },
                {
                  text: "扩展与验证",
                  link: "/dev/components/proto/05-extending",
                },
                {
                  text: "高级专题",
                  collapsed: false,
                  items: [
                    {
                      text: "wire schema 与兼容规则",
                      link: "/dev/components/proto/advanced/wire-schema",
                    },
                    {
                      text: "UDP 会话与可靠性",
                      link: "/dev/components/proto/advanced/udp-session",
                    },
                    {
                      text: "存储与回放",
                      link: "/dev/components/proto/advanced/storage-playback",
                    },
                    {
                      text: "管理服务与路由",
                      link: "/dev/components/proto/advanced/management-api",
                    },
                    {
                      text: "内核分层与并发",
                      link: "/dev/components/proto/advanced/kernel-concurrency",
                    },
                  ],
                },
                {
                  text: "接口参考",
                  link: "/dev/components/proto/api",
                },
              ],
            },
            {
              text: "fly_stick",
              collapsed: false,
              items: [
                { text: "概览", link: "/dev/components/fly_stick" },
                {
                  text: "架构与分层",
                  link: "/dev/components/fly_stick/01-architecture",
                },
                {
                  text: "实现细节",
                  link: "/dev/components/fly_stick/02-implementation",
                },
                {
                  text: "描述契约",
                  link: "/dev/components/fly_stick/03-device-description-contract",
                },
                {
                  text: "扩展点",
                  link: "/dev/components/fly_stick/04-extending",
                },
                { text: "接口参考", link: "/dev/components/fly_stick/api" },
              ],
            },
            { text: "docs", link: "/dev/components/docs" },
          ],
        },
        {
          text: "模型",
          collapsed: false,
          items: [
            {
              text: "quad",
              collapsed: false,
              items: [
                { text: "概览", link: "/dev/components/quad" },
                {
                  text: "装配与语义边界",
                  link: "/dev/components/quad/01-architecture",
                },
                {
                  text: "块方程与参数化",
                  link: "/dev/components/quad/02-blocks-config",
                },
                {
                  text: "验证与扩展",
                  link: "/dev/components/quad/03-verification",
                },
              ],
            },
            {
              text: "gtm",
              collapsed: false,
              items: [
                { text: "概览", link: "/dev/components/gtm" },
                {
                  text: "装配与语义边界",
                  link: "/dev/components/gtm/01-architecture",
                },
                {
                  text: "块方程与气动数据",
                  link: "/dev/components/gtm/02-aero-data",
                },
                {
                  text: "验证与扩展",
                  link: "/dev/components/gtm/03-verification",
                },
              ],
            },
            {
              text: "f16",
              collapsed: false,
              items: [
                { text: "概览", link: "/dev/components/f16" },
                {
                  text: "装配与语义边界",
                  link: "/dev/components/f16/01-architecture",
                },
                {
                  text: "气动数据与块方程",
                  link: "/dev/components/f16/02-aero-data",
                },
                {
                  text: "验证与扩展",
                  link: "/dev/components/f16/03-verification",
                },
              ],
            },
            {
              text: "evtol",
              collapsed: false,
              items: [
                { text: "概览", link: "/dev/components/evtol" },
                {
                  text: "装配与语义边界",
                  link: "/dev/components/evtol/01-architecture",
                },
                {
                  text: "块方程与配置",
                  link: "/dev/components/evtol/02-blocks-config",
                },
                {
                  text: "验证与扩展",
                  link: "/dev/components/evtol/03-verification",
                },
              ],
            },
          ],
        },
      ],
      "/api/": [
        {
          text: "API 参考",
          items: [{ text: "概述", link: "/api/" }],
        },
        { text: "fly_ruler_core", items: apiSidebar("core") },
        { text: "fly_ruler_std", items: apiSidebar("std") },
        { text: "fly_ruler_docs", items: apiSidebar("docs") },
        { text: "fly_ruler_proto_python", items: apiSidebar("proto") },
        { text: "fly_stick", items: apiSidebar("fly_stick") },
        { text: "fr_quad", items: apiSidebar("quad") },
        { text: "fr_gtm", items: apiSidebar("gtm") },
        { text: "fr_f16", items: apiSidebar("f16") },
        { text: "fr_evtol", items: apiSidebar("evtol") },
      ],
    },
  },
});

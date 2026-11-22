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

import { nav, readerSidebars } from "./navigation/reader.mts";
import { developer } from "./navigation/developer.mts";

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
 * 阅读目录见 navigation/；链接门禁校验构建后的侧栏。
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
    docFooter: { prev: "上一篇", next: "下一篇" },
    sidebarMenuLabel: "栏目目录",
    outline: { label: "本页目录" },
    returnToTopLabel: "回到顶部",
    nav,
    sidebar: {
      ...readerSidebars,
      "/dev/": developer,
      "/api/": [
        {
          text: "API 参考",
          items: [{ text: "概述", link: "/api/" }],
        },
        { text: "fly_ruler_core", items: apiSidebar("core") },
        { text: "fly_ruler_std", items: apiSidebar("std") },
        { text: "fly_ruler_docs", items: apiSidebar("docs") },
        { text: "fly_ruler_ros2", items: apiSidebar("ros2") },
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

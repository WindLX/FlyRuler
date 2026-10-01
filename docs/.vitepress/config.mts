import { defineConfig } from "vitepress";
import texmath from "markdown-it-texmath";
import katex from "katex";

export default defineConfig({
  title: "FlyRuler",
  description: "理解、使用与维护 FlyRuler",
  lang: "zh-CN",
  srcExclude: ["AGENTS.md", "README.md"],
  markdown: {
    config: (md) => {
      md.use(texmath, { engine: katex });
    },
  },
  head: [["link", { rel: "stylesheet", href: "/katex.min.css" }]],
  themeConfig: {
    logo: "/fly_ruler.svg",
    search: { provider: "local" },
    nav: [
      { text: "开始使用", link: "/start/installation" },
      { text: "核心概念", link: "/concepts/modeling" },
      { text: "组件", link: "/components/core/" },
      { text: "接口参考", link: "/reference/hybrid-runtime" },
      { text: "维护", link: "/maintain/workspace" },
    ],
    sidebar: [
      {
        text: "开始使用",
        items: [
          { text: "能力与阅读路线", link: "/" },
          { text: "安装与开发环境", link: "/start/installation" },
          { text: "首个完整任务", link: "/start/first-task" },
        ],
      },
      {
        text: "核心概念",
        items: [
          { text: "声明、编译与执行", link: "/concepts/modeling" },
          { text: "混合状态与输出时序", link: "/concepts/state-timing" },
        ],
      },
      {
        text: "组件",
        items: [
          { text: "core：建模与编译", link: "/components/core/" },
          { text: "std：记录与回读", link: "/components/std/" },
        ],
      },
      {
        text: "参考",
        items: [
          { text: "样板使用的运行接口", link: "/reference/hybrid-runtime" },
        ],
      },
      {
        text: "维护",
        items: [
          { text: "工作区与源码导航", link: "/maintain/workspace" },
          { text: "文档规范与样板审阅", link: "/maintain/documentation" },
          { text: "Itemark 与接手", link: "/maintain/itemark" },
        ],
      },
    ],
  },
});

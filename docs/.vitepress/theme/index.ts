/**
 * VitePress 主题入口：在默认主题上注册 `Mermaid` 组件。
 *
 * 职责：继承默认主题，把 `Mermaid.vue` 注册为全局组件，供 `config.mts` 里从
 * `mermaid` 围栏生成的 `<Mermaid graph="…" />` 使用；同时加载站点样式 `style.css`。
 * 用法：由 VitePress 在构建与预览时自动加载，不是命令行入口。
 * 退出码：本文件自身不产生退出码；组件注册或样式加载失败会让构建以非 0 退出。
 */

import DefaultTheme from "vitepress/theme";

import Mermaid from "./components/Mermaid.vue";
import "./style.css";

/** 扩展默认主题的 Vue 应用配置。 */
export default {
  extends: DefaultTheme,
  /**
   * 注册站点自定义组件。
   *
   * @param app VitePress 创建的 Vue 应用实例。
   */
  enhanceApp({ app }) {
    app.component("Mermaid", Mermaid);
  },
};

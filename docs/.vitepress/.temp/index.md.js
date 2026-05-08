import { ssrRenderAttrs } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"","description":"","frontmatter":{"layout":"home","hero":{"name":"FlyRuler","text":"飞行器建模、仿真与结果检查工作区","tagline":"统一的核心内核、标准库与本地可视化工具链","actions":[{"theme":"brand","text":"快速开始","link":"/getting-started"},{"theme":"alt","text":"系统架构","link":"/architecture"}]},"features":[{"title":"fly_ruler_core","details":"Rust 内核，负责拓扑建模、结构分析、编译与 Python 绑定。"},{"title":"fly_ruler_std","details":"Python 标准库，负责标准 Block、后端抽象、积分器与结果记录。"},{"title":"fly_ruler_plot","details":"Node 单进程本地工具，用于浏览和分析 Parquet 仿真结果。"}]},"headers":[],"relativePath":"index.md","filePath":"index.md"}');
const _sfc_main = { name: "index.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h2 id="文档目标" tabindex="-1">文档目标 <a class="header-anchor" href="#文档目标" aria-label="Permalink to “文档目标”">​</a></h2><p>本套文档面向三类读者：</p><ul><li>使用 FlyRuler 进行建模与仿真的工程师</li><li>需要部署或集成工具链的开发者</li><li>参与 FlyRuler 内核、标准库或工具开发的贡献者</li></ul><h2 id="当前主线" tabindex="-1">当前主线 <a class="header-anchor" href="#当前主线" aria-label="Permalink to “当前主线”">​</a></h2><p>FlyRuler 当前以三个活跃项目为主：</p><ul><li><code>packages/fly_ruler_core</code></li><li><code>packages/fly_ruler_std</code></li><li><code>toolkit/fly_ruler_plot</code></li></ul><p>以下历史模块已不再作为主线交付对象：</p><ul><li><code>packages/fly_ruler</code></li><li><code>fly_ruler_link</code></li><li><code>fly_ruler_link_backend</code></li></ul><h2 id="阅读建议" tabindex="-1">阅读建议 <a class="header-anchor" href="#阅读建议" aria-label="Permalink to “阅读建议”">​</a></h2><ul><li>想尽快跑通示例：先看 <a href="/getting-started.html">快速开始</a></li><li>想理解系统组成：看 <a href="/architecture.html">系统架构</a></li><li>想开发内核：看 <a href="/core.html">fly_ruler_core</a></li><li>想开发标准库：看 <a href="/std.html">fly_ruler_std</a></li><li>想使用结果检查工具：看 <a href="/plot.html">fly_ruler_plot</a></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("index.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const index = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  index as default
};

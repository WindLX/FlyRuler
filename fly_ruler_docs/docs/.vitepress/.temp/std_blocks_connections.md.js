import { ssrRenderAttrs } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"Connections","description":"","frontmatter":{},"headers":[],"relativePath":"std/blocks/connections.md","filePath":"std/blocks/connections.md"}');
const _sfc_main = { name: "std/blocks/connections.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="connections" tabindex="-1">Connections <a class="header-anchor" href="#connections" aria-label="Permalink to “Connections”">​</a></h1><h2 id="description" tabindex="-1">Description <a class="header-anchor" href="#description" aria-label="Permalink to “Description”">​</a></h2><p>Connection 类 Block 负责信号路由，不引入额外物理状态。它们适用于将标量/向量信号重新组织成更适合下游 Block 消费的结构。</p><h2 id="available-blocks" tabindex="-1">Available Blocks <a class="header-anchor" href="#available-blocks" aria-label="Permalink to “Available Blocks”">​</a></h2><table tabindex="0"><thead><tr><th>Block</th><th>用途</th></tr></thead><tbody><tr><td><a href="/std/blocks/mux.html">Mux</a></td><td>将多个输入拼接成单一向量</td></tr><tr><td><a href="/std/blocks/demux.html">Demux</a></td><td>将单一向量拆分为多个输出</td></tr><tr><td><a href="/std/blocks/selector.html">Selector</a></td><td>从输入向量中抽取指定元素</td></tr></tbody></table><h2 id="typical-use" tabindex="-1">Typical Use <a class="header-anchor" href="#typical-use" aria-label="Permalink to “Typical Use”">​</a></h2><ul><li>控制面命令组装</li><li>状态向量拆分给多个子模型</li><li>传感器或监视信号选通</li></ul><h2 id="related-categories" tabindex="-1">Related Categories <a class="header-anchor" href="#related-categories" aria-label="Permalink to “Related Categories”">​</a></h2><ul><li><a href="/std/blocks/actuators.html">Actuators</a></li><li><a href="/std/blocks/continuous-systems.html">Continuous Systems</a></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("std/blocks/connections.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const connections = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  connections as default
};

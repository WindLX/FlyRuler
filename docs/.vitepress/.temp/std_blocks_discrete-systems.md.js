import { ssrRenderAttrs } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"Discrete Systems","description":"","frontmatter":{},"headers":[],"relativePath":"std/blocks/discrete-systems.md","filePath":"std/blocks/discrete-systems.md"}');
const _sfc_main = { name: "std/blocks/discrete-systems.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="discrete-systems" tabindex="-1">Discrete Systems <a class="header-anchor" href="#discrete-systems" aria-label="Permalink to “Discrete Systems”">​</a></h1><h2 id="description" tabindex="-1">Description <a class="header-anchor" href="#description" aria-label="Permalink to “Description”">​</a></h2><p>Discrete Systems 类 Block 提供以步为单位更新的离散信号存储和延迟能力。它们不依赖连续积分器，但依赖执行模型的离散步推进。</p><h2 id="available-blocks" tabindex="-1">Available Blocks <a class="header-anchor" href="#available-blocks" aria-label="Permalink to “Available Blocks”">​</a></h2><table tabindex="0"><thead><tr><th>Block</th><th>用途</th></tr></thead><tbody><tr><td><a href="/std/blocks/delay.html">Delay</a></td><td><code>z^-N</code> 多步延迟</td></tr><tr><td><a href="/std/blocks/memory.html">Memory</a></td><td>单步记忆</td></tr></tbody></table><h2 id="typical-use" tabindex="-1">Typical Use <a class="header-anchor" href="#typical-use" aria-label="Permalink to “Typical Use”">​</a></h2><ul><li>采样保持与一拍延迟</li><li>离散控制算法的历史值缓存</li><li>信号链上的传播延迟建模</li></ul><h2 id="related-categories" tabindex="-1">Related Categories <a class="header-anchor" href="#related-categories" aria-label="Permalink to “Related Categories”">​</a></h2><ul><li><a href="/std/blocks/connections.html">Connections</a></li><li><a href="/std/blocks/continuous-systems.html">Continuous Systems</a></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("std/blocks/discrete-systems.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const discreteSystems = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  discreteSystems as default
};

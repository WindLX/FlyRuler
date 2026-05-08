import { ssrRenderAttrs } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"Continuous Systems","description":"","frontmatter":{},"headers":[],"relativePath":"std/blocks/continuous-systems.md","filePath":"std/blocks/continuous-systems.md"}');
const _sfc_main = { name: "std/blocks/continuous-systems.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="continuous-systems" tabindex="-1">Continuous Systems <a class="header-anchor" href="#continuous-systems" aria-label="Permalink to “Continuous Systems”">​</a></h1><h2 id="description" tabindex="-1">Description <a class="header-anchor" href="#description" aria-label="Permalink to “Description”">​</a></h2><p>Continuous Systems 类 Block 表示连续时间动态方程。当前标准库以 <code>StateSpace</code> 为基础对象，用于线性系统、控制律原型和低阶气动近似模型的快速搭建。</p><h2 id="available-blocks" tabindex="-1">Available Blocks <a class="header-anchor" href="#available-blocks" aria-label="Permalink to “Available Blocks”">​</a></h2><table tabindex="0"><thead><tr><th>Block</th><th>用途</th></tr></thead><tbody><tr><td><a href="/std/blocks/state-space.html">StateSpace</a></td><td>标准线性状态空间模型</td></tr></tbody></table><h2 id="typical-use" tabindex="-1">Typical Use <a class="header-anchor" href="#typical-use" aria-label="Permalink to “Typical Use”">​</a></h2><ul><li>控制对象线性化结果验证</li><li>闭环控制器原型搭建</li><li>与执行器和风场模块组合形成快速原型模型</li></ul><h2 id="related-categories" tabindex="-1">Related Categories <a class="header-anchor" href="#related-categories" aria-label="Permalink to “Related Categories”">​</a></h2><ul><li><a href="/std/blocks/actuators.html">Actuators</a></li><li><a href="/std/blocks/discrete-systems.html">Discrete Systems</a></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("std/blocks/continuous-systems.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const continuousSystems = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  continuousSystems as default
};

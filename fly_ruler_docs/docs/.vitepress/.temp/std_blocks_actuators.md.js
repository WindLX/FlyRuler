import { ssrRenderAttrs } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"Actuators","description":"","frontmatter":{},"headers":[],"relativePath":"std/blocks/actuators.md","filePath":"std/blocks/actuators.md"}');
const _sfc_main = { name: "std/blocks/actuators.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="actuators" tabindex="-1">Actuators <a class="header-anchor" href="#actuators" aria-label="Permalink to “Actuators”">​</a></h1><h2 id="description" tabindex="-1">Description <a class="header-anchor" href="#description" aria-label="Permalink to “Description”">​</a></h2><p>Actuator 类 Block 用于把理想控制指令转换为带动态、幅值限制和速率限制的执行机构响应。当前库中提供 <code>SimpleActuator</code>，用于舵面、节流阀或任意低阶执行机构原型建模。</p><h2 id="available-blocks" tabindex="-1">Available Blocks <a class="header-anchor" href="#available-blocks" aria-label="Permalink to “Available Blocks”">​</a></h2><table tabindex="0"><thead><tr><th>Block</th><th>用途</th></tr></thead><tbody><tr><td><a href="/std/blocks/simple-actuator.html">SimpleActuator</a></td><td>一阶执行器动态，支持位置限幅和速率限制</td></tr></tbody></table><h2 id="typical-use" tabindex="-1">Typical Use <a class="header-anchor" href="#typical-use" aria-label="Permalink to “Typical Use”">​</a></h2><ul><li>舵机、作动筒、油门等命令跟踪模型</li><li>控制律闭环中的执行器带宽和饱和效应</li><li>Trim 与非 Trim 两种仿真模式切换</li></ul><h2 id="related-categories" tabindex="-1">Related Categories <a class="header-anchor" href="#related-categories" aria-label="Permalink to “Related Categories”">​</a></h2><ul><li><a href="/std/blocks/continuous-systems.html">Continuous Systems</a></li><li><a href="/std/blocks/physics.html">Physics</a></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("std/blocks/actuators.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const actuators = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  actuators as default
};

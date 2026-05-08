import { ssrRenderAttrs } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"Physics","description":"","frontmatter":{},"headers":[],"relativePath":"std/blocks/physics.md","filePath":"std/blocks/physics.md"}');
const _sfc_main = { name: "std/blocks/physics.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="physics" tabindex="-1">Physics <a class="header-anchor" href="#physics" aria-label="Permalink to “Physics”">​</a></h1><h2 id="description" tabindex="-1">Description <a class="header-anchor" href="#description" aria-label="Permalink to “Description”">​</a></h2><p>Physics 类 Block 为飞行动力学建模提供基础物理对象。当前包括重力模型和六自由度刚体方程，是构建飞行器主运动学/动力学模型的核心。</p><h2 id="available-blocks" tabindex="-1">Available Blocks <a class="header-anchor" href="#available-blocks" aria-label="Permalink to “Available Blocks”">​</a></h2><table tabindex="0"><thead><tr><th>Block</th><th>用途</th></tr></thead><tbody><tr><td><a href="/std/blocks/constant-gravity.html">ConstantGravity</a></td><td>常值重力模型</td></tr><tr><td><a href="/std/blocks/wgs84-gravity.html">WGS84Gravity</a></td><td>考虑纬度与高度修正的重力模型</td></tr><tr><td><a href="/std/blocks/rigid-body-6dof.html">RigidBody6DOF</a></td><td>刚体六自由度动力学</td></tr></tbody></table><h2 id="typical-use" tabindex="-1">Typical Use <a class="header-anchor" href="#typical-use" aria-label="Permalink to “Typical Use”">​</a></h2><ul><li>6-DOF 飞行动力学主模型</li><li>全局飞行与局部战术飞行两类重力精度需求切换</li><li>与风场、气动、推进及控制律模型耦合</li></ul><h2 id="related-categories" tabindex="-1">Related Categories <a class="header-anchor" href="#related-categories" aria-label="Permalink to “Related Categories”">​</a></h2><ul><li><a href="/std/blocks/wind.html">Wind</a></li><li><a href="/std/conventions.html">Modeling Conventions</a></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("std/blocks/physics.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const physics = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  physics as default
};

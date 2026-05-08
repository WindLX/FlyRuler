import { ssrRenderAttrs } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"Libraries Overview","description":"","frontmatter":{},"headers":[],"relativePath":"std/libs/overview.md","filePath":"std/libs/overview.md"}');
const _sfc_main = { name: "std/libs/overview.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="libraries-overview" tabindex="-1">Libraries Overview <a class="header-anchor" href="#libraries-overview" aria-label="Permalink to “Libraries Overview”">​</a></h1><h2 id="description" tabindex="-1">Description <a class="header-anchor" href="#description" aria-label="Permalink to “Description”">​</a></h2><p><code>fly_ruler_std.libs</code> 提供与 Block 配套使用的工程函数库。它们主要承担坐标变换、姿态表示、标准大气和单位换算等职责，适合作为模型定义、派生量计算和后处理逻辑的基础工具。</p><h2 id="available-libraries" tabindex="-1">Available Libraries <a class="header-anchor" href="#available-libraries" aria-label="Permalink to “Available Libraries”">​</a></h2><table tabindex="0"><thead><tr><th>Library</th><th>用途</th></tr></thead><tbody><tr><td><a href="/std/libs/atmosphere.html">atmosphere</a></td><td>标准大气性质计算</td></tr><tr><td><a href="/std/libs/coordinates.html">coordinates</a></td><td>坐标变换、航迹角与导航位置换算</td></tr><tr><td><a href="/std/libs/linear.html">linear</a></td><td>线性系统辅助库预留位置</td></tr><tr><td><a href="/std/libs/rotation.html">rotation</a></td><td>四元数与姿态变换原语</td></tr><tr><td><a href="/std/libs/units.html">units</a></td><td>单位换算</td></tr></tbody></table><h2 id="typical-use" tabindex="-1">Typical Use <a class="header-anchor" href="#typical-use" aria-label="Permalink to “Typical Use”">​</a></h2><ul><li><code>RigidBody6DOF</code> 输出派生量</li><li>风场和气动角度转换</li><li>标准大气、大地坐标和工程量单位统一</li></ul><h2 id="see-also" tabindex="-1">See Also <a class="header-anchor" href="#see-also" aria-label="Permalink to “See Also”">​</a></h2><ul><li><a href="/std/conventions.html">Modeling Conventions</a></li><li><a href="/std/blocks/physics.html">Physics</a></li><li><a href="/std/blocks/wind.html">Wind</a></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("std/libs/overview.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const overview = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  overview as default
};

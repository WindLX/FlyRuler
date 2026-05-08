import { ssrRenderAttrs } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"Wind","description":"","frontmatter":{},"headers":[],"relativePath":"std/blocks/wind.md","filePath":"std/blocks/wind.md"}');
const _sfc_main = { name: "std/blocks/wind.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="wind" tabindex="-1">Wind <a class="header-anchor" href="#wind" aria-label="Permalink to “Wind”">​</a></h1><h2 id="description" tabindex="-1">Description <a class="header-anchor" href="#description" aria-label="Permalink to “Description”">​</a></h2><p>Wind 类 Block 提供稳态风、风切变和随机湍流建模能力。它们可以直接为气动、导航或飞行动力学主模型提供外界扰动输入。</p><h2 id="available-blocks" tabindex="-1">Available Blocks <a class="header-anchor" href="#available-blocks" aria-label="Permalink to “Available Blocks”">​</a></h2><table tabindex="0"><thead><tr><th>Block</th><th>用途</th></tr></thead><tbody><tr><td><a href="/std/blocks/wind-shear.html">WindShear</a></td><td>基于 MIL-F-8785C 的风切变系数</td></tr><tr><td><a href="/std/blocks/steady-wind.html">SteadyWind</a></td><td>稳态风速向量生成</td></tr><tr><td><a href="/std/blocks/dryden-turbulence.html">DrydenTurbulence</a></td><td>Dryden 随机湍流模型</td></tr></tbody></table><h2 id="typical-use" tabindex="-1">Typical Use <a class="header-anchor" href="#typical-use" aria-label="Permalink to “Typical Use”">​</a></h2><ul><li>机场起降场景的低空风切变建模</li><li>给刚体模型叠加稳态背景风和阵风</li><li>对控制律进行鲁棒性与扰动响应验证</li></ul><h2 id="related-categories" tabindex="-1">Related Categories <a class="header-anchor" href="#related-categories" aria-label="Permalink to “Related Categories”">​</a></h2><ul><li><a href="/std/blocks/physics.html">Physics</a></li><li><a href="/std/libs/coordinates.html">coordinates</a></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("std/blocks/wind.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const wind = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  wind as default
};

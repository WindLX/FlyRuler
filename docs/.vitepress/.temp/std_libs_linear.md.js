import { ssrRenderAttrs } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"linear","description":"","frontmatter":{},"headers":[],"relativePath":"std/libs/linear.md","filePath":"std/libs/linear.md"}');
const _sfc_main = { name: "std/libs/linear.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="linear" tabindex="-1">linear <a class="header-anchor" href="#linear" aria-label="Permalink to “linear”">​</a></h1><h2 id="purpose" tabindex="-1">Purpose <a class="header-anchor" href="#purpose" aria-label="Permalink to “Purpose”">​</a></h2><p>预留线性系统辅助库位置。</p><h2 id="available-functions" tabindex="-1">Available Functions <a class="header-anchor" href="#available-functions" aria-label="Permalink to “Available Functions”">​</a></h2><p>当前 <code>packages/fly_ruler_std/src/fly_ruler_std/libs/linear.py</code> 为空文件，标准库尚未提供公开的线性代数或控制分析辅助函数。</p><h2 id="function-reference" tabindex="-1">Function Reference <a class="header-anchor" href="#function-reference" aria-label="Permalink to “Function Reference”">​</a></h2><p>无。</p><h2 id="frames-units-conventions" tabindex="-1">Frames / Units / Conventions <a class="header-anchor" href="#frames-units-conventions" aria-label="Permalink to “Frames / Units / Conventions”">​</a></h2><p>不适用。</p><h2 id="usage-examples" tabindex="-1">Usage Examples <a class="header-anchor" href="#usage-examples" aria-label="Permalink to “Usage Examples”">​</a></h2><p>推荐当前直接使用：</p><ul><li><a href="/std/blocks/state-space.html">StateSpace</a></li><li><code>numpy</code></li><li>上层建模脚本中的自定义矩阵构造逻辑</li></ul><h2 id="related-blocks" tabindex="-1">Related Blocks <a class="header-anchor" href="#related-blocks" aria-label="Permalink to “Related Blocks”">​</a></h2><ul><li><a href="/std/blocks/state-space.html">StateSpace</a></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("std/libs/linear.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const linear = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  linear as default
};

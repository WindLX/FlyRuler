import { ssrRenderAttrs, ssrRenderStyle } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"fly_ruler_core","description":"","frontmatter":{},"headers":[],"relativePath":"core.md","filePath":"core.md"}');
const _sfc_main = { name: "core.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="fly-ruler-core" tabindex="-1">fly_ruler_core <a class="header-anchor" href="#fly-ruler-core" aria-label="Permalink to “fly_ruler_core”">​</a></h1><h2 id="定位" tabindex="-1">定位 <a class="header-anchor" href="#定位" aria-label="Permalink to “定位”">​</a></h2><p><code>fly_ruler_core</code> 是整个工作区的内核层，面向结构建模与分析，而不是直接面向最终用户的完整仿真工作流。</p><h2 id="主要功能" tabindex="-1">主要功能 <a class="header-anchor" href="#主要功能" aria-label="Permalink to “主要功能”">​</a></h2><ul><li>系统、Block、端口、连接的统一拓扑表达</li><li>路由分析</li><li>信号与状态布局分析</li><li>执行顺序分析</li><li>Python 绑定</li></ul><h2 id="使用场景" tabindex="-1">使用场景 <a class="header-anchor" href="#使用场景" aria-label="Permalink to “使用场景”">​</a></h2><ul><li>作为 <code>fly_ruler_std</code> 的底层依赖</li><li>为高层建模代码提供编译目标</li><li>为运行时求解器提供结构化分析结果</li></ul><h2 id="开发命令" tabindex="-1">开发命令 <a class="header-anchor" href="#开发命令" aria-label="Permalink to “开发命令”">​</a></h2><div class="language-bash"><button title="Copy Code" class="copy"></button><span class="lang">bash</span><pre class="shiki shiki-themes github-light github-dark" style="${ssrRenderStyle({ "--shiki-light": "#24292e", "--shiki-dark": "#e1e4e8", "--shiki-light-bg": "#fff", "--shiki-dark-bg": "#24292e" })}" tabindex="0" dir="ltr"><code><span class="line"><span style="${ssrRenderStyle({ "--shiki-light": "#005CC5", "--shiki-dark": "#79B8FF" })}">cd</span><span style="${ssrRenderStyle({ "--shiki-light": "#032F62", "--shiki-dark": "#9ECBFF" })}"> packages/fly_ruler_core</span></span>
<span class="line"><span style="${ssrRenderStyle({ "--shiki-light": "#6F42C1", "--shiki-dark": "#B392F0" })}">just</span><span style="${ssrRenderStyle({ "--shiki-light": "#032F62", "--shiki-dark": "#9ECBFF" })}"> setup</span></span>
<span class="line"><span style="${ssrRenderStyle({ "--shiki-light": "#6F42C1", "--shiki-dark": "#B392F0" })}">just</span><span style="${ssrRenderStyle({ "--shiki-light": "#032F62", "--shiki-dark": "#9ECBFF" })}"> develop</span></span>
<span class="line"><span style="${ssrRenderStyle({ "--shiki-light": "#6F42C1", "--shiki-dark": "#B392F0" })}">just</span><span style="${ssrRenderStyle({ "--shiki-light": "#032F62", "--shiki-dark": "#9ECBFF" })}"> test</span></span>
<span class="line"><span style="${ssrRenderStyle({ "--shiki-light": "#6F42C1", "--shiki-dark": "#B392F0" })}">just</span><span style="${ssrRenderStyle({ "--shiki-light": "#032F62", "--shiki-dark": "#9ECBFF" })}"> check</span></span></code></pre></div><h2 id="接口视角" tabindex="-1">接口视角 <a class="header-anchor" href="#接口视角" aria-label="Permalink to “接口视角”">​</a></h2><h3 id="rust-侧" tabindex="-1">Rust 侧 <a class="header-anchor" href="#rust-侧" aria-label="Permalink to “Rust 侧”">​</a></h3><ul><li><code>model</code></li><li><code>analysis</code></li><li><code>ffi</code></li><li><code>error</code></li></ul><h3 id="python-侧" tabindex="-1">Python 侧 <a class="header-anchor" href="#python-侧" aria-label="Permalink to “Python 侧”">​</a></h3><ul><li><code>fly_ruler_core.core</code></li><li><code>fly_ruler_core.compiler</code></li><li><code>fly_ruler_core.serializers</code></li></ul><h2 id="文档入口" tabindex="-1">文档入口 <a class="header-anchor" href="#文档入口" aria-label="Permalink to “文档入口”">​</a></h2><ul><li>项目 README</li><li><code>docs/ARCHITECTURE.md</code></li><li><code>DEVELOPMENT.md</code></li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("core.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const core = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  core as default
};

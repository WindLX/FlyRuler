import { ssrRenderAttrs, ssrRenderStyle } from "vue/server-renderer";
import { useSSRContext } from "vue";
import { _ as _export_sfc } from "./plugin-vue_export-helper.1tPrXgE0.js";
const __pageData = JSON.parse('{"title":"系统架构","description":"","frontmatter":{},"headers":[],"relativePath":"architecture.md","filePath":"architecture.md"}');
const _sfc_main = { name: "architecture.md" };
function _sfc_ssrRender(_ctx, _push, _parent, _attrs, $props, $setup, $data, $options) {
  _push(`<div${ssrRenderAttrs(_attrs)}><h1 id="系统架构" tabindex="-1">系统架构 <a class="header-anchor" href="#系统架构" aria-label="Permalink to “系统架构”">​</a></h1><p>FlyRuler 当前采用“核心内核 + Python 标准库 + 本地工具链”的三层结构。</p><h2 id="总体视图" tabindex="-1">总体视图 <a class="header-anchor" href="#总体视图" aria-label="Permalink to “总体视图”">​</a></h2><div class="language-text"><button title="Copy Code" class="copy"></button><span class="lang">text</span><pre class="shiki shiki-themes github-light github-dark" style="${ssrRenderStyle({ "--shiki-light": "#24292e", "--shiki-dark": "#e1e4e8", "--shiki-light-bg": "#fff", "--shiki-dark-bg": "#24292e" })}" tabindex="0" dir="ltr"><code><span class="line"><span>User / Engineer</span></span>
<span class="line"><span>   │</span></span>
<span class="line"><span>   ├── fly_ruler_plot</span></span>
<span class="line"><span>   │      读取 Parquet 结果并可视化</span></span>
<span class="line"><span>   │</span></span>
<span class="line"><span>   └── fly_ruler_std</span></span>
<span class="line"><span>          建模、运行、记录</span></span>
<span class="line"><span>             │</span></span>
<span class="line"><span>             ▼</span></span>
<span class="line"><span>        fly_ruler_core</span></span>
<span class="line"><span>          拓扑、分析、编译、绑定</span></span></code></pre></div><h2 id="分层职责" tabindex="-1">分层职责 <a class="header-anchor" href="#分层职责" aria-label="Permalink to “分层职责”">​</a></h2><h3 id="_1-fly-ruler-core" tabindex="-1">1. <code>fly_ruler_core</code> <a class="header-anchor" href="#_1-fly-ruler-core" aria-label="Permalink to “1. fly_ruler_core”">​</a></h3><p>负责：</p><ul><li>拓扑数据结构</li><li>连接与端口建模</li><li>路由、布局、调度分析</li><li>Python 绑定</li></ul><h3 id="_2-fly-ruler-std" tabindex="-1">2. <code>fly_ruler_std</code> <a class="header-anchor" href="#_2-fly-ruler-std" aria-label="Permalink to “2. fly_ruler_std”">​</a></h3><p>负责：</p><ul><li>标准 Block</li><li>后端抽象</li><li>积分器与运行时</li><li>Recorder</li><li>示例与测试</li></ul><h3 id="_3-fly-ruler-plot" tabindex="-1">3. <code>fly_ruler_plot</code> <a class="header-anchor" href="#_3-fly-ruler-plot" aria-label="Permalink to “3. fly_ruler_plot”">​</a></h3><p>负责：</p><ul><li>发现仿真输出数据</li><li>查询 Parquet 结果</li><li>在浏览器中可视化曲线与批次</li></ul><h2 id="数据流" tabindex="-1">数据流 <a class="header-anchor" href="#数据流" aria-label="Permalink to “数据流”">​</a></h2><ol><li>使用 <code>fly_ruler_std</code> 定义系统</li><li>调用 <code>fly_ruler_core</code> 编译模型</li><li>运行时推进仿真</li><li><code>Recorder</code> 输出 Parquet</li><li><code>fly_ruler_plot</code> 读取并展示结果</li></ol><h2 id="当前边界" tabindex="-1">当前边界 <a class="header-anchor" href="#当前边界" aria-label="Permalink to “当前边界”">​</a></h2><p>当前主线不包括：</p><ul><li>旧版 Python-only core</li><li>Link 编辑器重建线</li><li>Python Web API 形式的 plot 服务</li></ul></div>`);
}
const _sfc_setup = _sfc_main.setup;
_sfc_main.setup = (props, ctx) => {
  const ssrContext = useSSRContext();
  (ssrContext.modules || (ssrContext.modules = /* @__PURE__ */ new Set())).add("architecture.md");
  return _sfc_setup ? _sfc_setup(props, ctx) : void 0;
};
const architecture = /* @__PURE__ */ _export_sfc(_sfc_main, [["ssrRender", _sfc_ssrRender]]);
export {
  __pageData,
  architecture as default
};

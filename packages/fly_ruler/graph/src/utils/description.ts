// 模块职责：把模型描述的 Markdown 与 TeX 转成可展示的 HTML。声明文本始终保存在 IR 中，
// HTML 仅由 MarkdownIt 和 KaTeX 生成：禁用原生 HTML，沿用 MarkdownIt 的链接协议校验，
// KaTeX 不接受 HTML/外部资源命令。代码中的美元符号不会被当作公式处理。
import MarkdownIt from 'markdown-it'
import { katex } from '@mdit/plugin-katex'

const markdown = new MarkdownIt({ html: false, breaks: true, linkify: true }).use(katex, {
  delimiters: 'all',
  mathFence: true,
  trust: false,
  throwOnError: false,
  output: 'htmlAndMathml',
})

markdown.renderer.rules.link_open = (tokens, index, options, _env, renderer) => {
  const token = tokens[index]!
  const href = token.attrGet('href')
  if (typeof href === 'string' && !href.startsWith('#')) {
    token.attrSet('target', '_blank')
    token.attrSet('rel', 'noopener noreferrer')
  }
  return renderer.renderToken(tokens, index, options)
}

// 表格有自己的横向滚动区，不让宽表格把检视面板撑宽。
markdown.renderer.rules.table_open = () => '<div class="description-table"><table>\n'
markdown.renderer.rules.table_close = () => '</table></div>\n'

/** 渲染完整描述；空白文本不产生段落或占位元素。 */
export function renderDescription(source: string): string {
  return markdown.render(source)
}

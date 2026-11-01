import { assert, test } from 'vitest'
import { renderDescription } from '../../src/utils/description.ts'

test('descriptions render Markdown structure, links, and plain line breaks', () => {
  const html = renderDescription(
    '## Model\n\nFirst **bold** line\nsecond `x` line.\n\n- force\n- moment\n\n[Docs](https://example.com/model)\n\n| Input | Unit |\n| --- | --- |\n| force | N |',
  )
  for (const expected of [
    '<h2>',
    '<strong>bold</strong>',
    '<br>',
    '<code>x</code>',
    '<ul>',
    '<li>force</li>',
    '<div class="description-table"><table>',
    'href="https://example.com/model"',
    'rel="noopener noreferrer"',
  ]) {
    assert.include(html, expected)
  }
  assert.deepEqual(renderDescription('  \n\n'), '')
})

test('descriptions render dollar, bracket, display, and fenced KaTeX', () => {
  for (const source of [
    String.raw`$\frac{x^2}{2}$`,
    String.raw`\(\alpha+\beta\)`,
    String.raw`$$\begin{bmatrix}1&2\\3&4\end{bmatrix}$$`,
    String.raw`\[\int_0^T u(t)\,dt\]`,
    '```math\nx^2+y^2=z^2\n```',
  ]) {
    const html = renderDescription(source)
    assert.include(html, 'class="katex"')
    assert.include(html, '<math')
  }
  const display = renderDescription(String.raw`$$x+y$$`)
  assert.include(display, 'class="katex-display"')
})

test('description code keeps math and HTML literal', () => {
  const source = "`$x$`\n\n```python\nvalue = '$x$ <b>literal</b>'\n```\n\nEscaped \\$x$"
  const html = renderDescription(source)
  assert.include(html, '<code>$x$</code>')
  assert.include(html, '&lt;b&gt;literal&lt;/b&gt;')
  assert.isOk(!html.includes('class="katex"'))
})

test('descriptions escape raw HTML and reject executable links and math commands', () => {
  const html = renderDescription(
    String.raw`<img src=x onerror=alert(1)> <script>alert(1)</script>

[bad](javascript:alert%281%29) [data](data:text/html,evil) [good](https://example.com)

$\href{javascript:alert(1)}{click}$ $\htmlStyle{color:red}{x}$`,
  )
  assert.isOk(!html.includes('<script>'))
  assert.isOk(!html.includes('<img src=x'))
  assert.isOk(!html.includes('href="javascript:'))
  assert.isOk(!html.includes('href="data:'))
  assert.include(html, '&lt;script&gt;')
  assert.include(html, 'href="https://example.com"')
})

test('invalid math is readable and math macros do not leak between descriptions', () => {
  const invalid = renderDescription(String.raw`$\frac{1}{$`)
  assert.include(invalid, 'katex-error')
  assert.include(invalid, String.raw`\frac{1}{`)
  renderDescription(String.raw`$\gdef\Shared{hello}\Shared$`)
  const next = renderDescription(String.raw`$\Shared$`)
  assert.include(next, '#cc0000')
})

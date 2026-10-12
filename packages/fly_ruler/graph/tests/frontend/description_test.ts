import { assert, assertEquals, assertStringIncludes } from "@std/assert";
import { renderDescription } from "../../src/utils/description.ts";

Deno.test("descriptions render Markdown structure, links, and plain line breaks", () => {
  const html = renderDescription(
    "## Model\n\nFirst **bold** line\nsecond `x` line.\n\n- force\n- moment\n\n[Docs](https://example.com/model)\n\n| Input | Unit |\n| --- | --- |\n| force | N |",
  );
  for (
    const expected of [
      "<h2>",
      "<strong>bold</strong>",
      "<br>",
      "<code>x</code>",
      "<ul>",
      "<li>force</li>",
      '<div class="description-table"><table>',
      'href="https://example.com/model"',
      'rel="noopener noreferrer"',
    ]
  ) {
    assertStringIncludes(html, expected);
  }
  assertEquals(renderDescription("  \n\n"), "");
});

Deno.test("descriptions render dollar, bracket, display, and fenced KaTeX", () => {
  for (
    const source of [
      String.raw`$\frac{x^2}{2}$`,
      String.raw`\(\alpha+\beta\)`,
      String.raw`$$\begin{bmatrix}1&2\\3&4\end{bmatrix}$$`,
      String.raw`\[\int_0^T u(t)\,dt\]`,
      "```math\nx^2+y^2=z^2\n```",
    ]
  ) {
    const html = renderDescription(source);
    assertStringIncludes(html, 'class="katex"');
    assertStringIncludes(html, "<math");
  }
  const display = renderDescription(String.raw`$$x+y$$`);
  assertStringIncludes(display, 'class="katex-display"');
});

Deno.test("description code keeps math and HTML literal", () => {
  const source =
    "`$x$`\n\n```python\nvalue = '$x$ <b>literal</b>'\n```\n\nEscaped \\$x$";
  const html = renderDescription(source);
  assertStringIncludes(html, "<code>$x$</code>");
  assertStringIncludes(html, "&lt;b&gt;literal&lt;/b&gt;");
  assert(!html.includes('class="katex"'));
});

Deno.test("descriptions escape raw HTML and reject executable links and math commands", () => {
  const html = renderDescription(
    String.raw`<img src=x onerror=alert(1)> <script>alert(1)</script>

[bad](javascript:alert%281%29) [data](data:text/html,evil) [good](https://example.com)

$\href{javascript:alert(1)}{click}$ $\htmlStyle{color:red}{x}$`,
  );
  assert(!html.includes("<script>"));
  assert(!html.includes("<img src=x"));
  assert(!html.includes('href="javascript:'));
  assert(!html.includes('href="data:'));
  assertStringIncludes(html, "&lt;script&gt;");
  assertStringIncludes(html, 'href="https://example.com"');
});

Deno.test("invalid math is readable and math macros do not leak between descriptions", () => {
  const invalid = renderDescription(String.raw`$\frac{1}{$`);
  assertStringIncludes(invalid, "katex-error");
  assertStringIncludes(invalid, String.raw`\frac{1}{`);
  renderDescription(String.raw`$\gdef\Shared{hello}\Shared$`);
  const next = renderDescription(String.raw`$\Shared$`);
  assertStringIncludes(next, "#cc0000");
});

import { readFile, readdir, stat } from "node:fs/promises";
import { dirname, extname, join, relative, resolve } from "node:path";
import { createMarkdownRenderer } from "vitepress";

const root = resolve(import.meta.dirname, "..");
const excluded = new Set([
  "node_modules",
  ".vitepress",
  "public",
  "scripts",
  "examples",
]);
const pages = [];
async function collect(directory) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    if (excluded.has(entry.name)) continue;
    const path = join(directory, entry.name);
    if (entry.isDirectory()) await collect(path);
    else if (
      entry.name.endsWith(".md") &&
      !["AGENTS.md", "README.md"].includes(entry.name)
    )
      pages.push(path);
  }
}
async function exists(path) {
  try {
    return (await stat(path)).isFile();
  } catch (error) {
    if (error.code === "ENOENT" || error.code === "ENOTDIR") return false;
    throw error;
  }
}
const renderer = await createMarkdownRenderer(root);
await collect(root);
const ids = new Map();
const texts = new Map();
for (const page of pages) {
  const text = await readFile(page, "utf8");
  texts.set(page, text);
  const html = await renderer.renderAsync(text, {
    path: page,
    relativePath: relative(root, page),
  });
  ids.set(
    page,
    new Set([...html.matchAll(/\bid="([^"]+)"/g)].map((match) => match[1])),
  );
}
const errors = [];
async function check(target, source, asset = false) {
  if (/^(?:[a-z][a-z+.-]*:|\/\/)/i.test(target)) return;
  const [rawPath, anchor] = target.split("#");
  const clean = decodeURIComponent(rawPath.split("?")[0]);
  let path = clean.startsWith("/")
    ? join(root, clean)
    : resolve(dirname(source), clean || source);
  if (!clean) path = source;
  const candidates = asset
    ? [path, join(root, "public", clean)]
    : extname(path) === ".md"
      ? [path]
      : extname(path) === ".html"
        ? [path.slice(0, -5) + ".md"]
        : [path + ".md", join(path, "index.md")];
  const existing = [];
  for (const candidate of candidates)
    if (await exists(candidate)) existing.push(candidate);
  if (!existing.length) {
    errors.push(relative(root, source) + " -> missing " + target);
    return;
  }
  if (anchor && !asset) {
    const page = existing[0];
    if (!ids.get(page)?.has(decodeURIComponent(anchor)))
      errors.push(relative(root, source) + " -> missing anchor " + target);
  }
}
for (const [page, text] of texts) {
  const withoutCode = text.replace(/^ *`{3}[\s\S]*?^ *`{3}.*$/gm, "");
  for (const match of withoutCode.matchAll(
    /(!?)\[[^\]]*\]\(([^)\s]+)(?:\s+[^)]*)?\)/g,
  ))
    await check(match[2], page, match[1] === "!");
  for (const match of text.matchAll(/^<<<\s+@\/([^\s#{]+)(?:[#{].*)?$/gm)) {
    if (!(await exists(join(root, match[1]))))
      errors.push(relative(root, page) + " -> missing snippet " + match[1]);
  }
}
const config = await readFile(join(root, ".vitepress/config.mts"), "utf8");
for (const match of config.matchAll(/\blink:\s*["']([^"']+)["']/g))
  await check(match[1], join(root, "index.md"));
for (const match of config.matchAll(/\b(?:logo|href):\s*["'](\/[^"']+)["']/g))
  await check(match[1], join(root, "index.md"), true);
const cssPath = join(root, "public", "katex.min.css");
const css = await readFile(cssPath, "utf8");
for (const match of css.matchAll(/url\(["']?([^)"']+)["']?\)/g))
  await check(match[1], cssPath, true);
if (errors.length) throw new Error(errors.join("\n"));
console.log(
  "Checked " +
    pages.length +
    " formal pages: routes, anchors, resources and executable snippet sources.",
);

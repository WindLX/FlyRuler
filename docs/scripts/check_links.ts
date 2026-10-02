/**
 * 校验文档站的链接、锚点、片段来源与导航登记。
 *
 * 职责：死链由 VitePress 构建负责；本脚本负责构建产物能查、源码查不了的部分：
 * 1. 链接目标（相对路径、根路径、`.md` / `.html` / 目录三种写法）；
 * 2. 锚点：对照 `dist/**\/*.html` 里真实存在的 `id`，而不是源码渲染结果；
 * 3. `<<< @/…` 引入的片段源文件存在，且没有被代码围栏包裹——VitePress 的片段
 *    导入必须裸写在正文里，一旦放进 ``` 围栏就只会原样输出字面文本，不会展开；
 * 4. 图片资源（含 `public/` 回退）与 `public/katex.min.css` 的 `url()`；
 * 5. `.vitepress/config.mts` 里用字面 `link:` 登记的页面，以及未登记的孤儿页；
 * 6. 正文不得链接进 `archive/`。
 *
 * 用法：`deno task test-links`（需要先执行 `just _build` 生成 `dist/`）。
 * 退出码：全部通过打印 `Checked N formal pages: …` 并退出 0；任一规则不满足时把
 * 所有失败行聚合成一条错误抛出，Deno 以退出码 1 结束。
 */

import { walk } from "@std/fs/walk";
import { dirname, extname, join, relative, resolve } from "@std/path";

/** 文档站根目录，即本脚本所在 `scripts/` 的上一级。 */
const docsRoot = resolve(import.meta.dirname!, "..");
/** VitePress 构建产物目录，锚点与页面存在性都对照它检查。 */
const distRoot = join(docsRoot, ".vitepress/dist");
/** VitePress 配置路径，用于核对页面是否已登记进导航。 */
const configPath = join(docsRoot, ".vitepress/config.mts");
/** 不参与扫描的目录：依赖、站点配置与产物、静态资源、脚本与示例。 */
const skippedDirs = [
  "node_modules",
  ".vitepress",
  "public",
  "scripts",
  "examples",
].map((name) => new RegExp(join(docsRoot, name)));
/** 不参与扫描的页面：面向维护者的说明，不属于正式正文。 */
const skippedPages = new Set(["AGENTS.md", "README.md"]);

/** 收集到的失败信息，末尾统一抛出。 */
const errors: string[] = [];

/** 判断路径是否存在且为普通文件；不存在返回 `false`，其它错误继续抛出。 */
async function isFile(path: string): Promise<boolean> {
  try {
    return (await Deno.stat(path)).isFile;
  } catch (error) {
    if (error instanceof Deno.errors.NotFound) return false;
    throw error;
  }
}

/** 递归收集正式正文页（`.md`），跳过 `skippedDirs` 与 `skippedPages`。 */
async function collectPages(): Promise<string[]> {
  const pages: string[] = [];
  for await (
    const entry of walk(docsRoot, {
      includeDirs: false,
      skip: skippedDirs,
    })
  ) {
    if (!entry.name.endsWith(".md") || skippedPages.has(entry.name)) continue;
    pages.push(entry.path);
  }
  return pages.sort();
}

/**
 * 扫描 `dist/` 下所有 HTML，提取真实存在的 `id="…"`。
 *
 * @returns 「产物相对路径 → 该页锚点集合」的映射，`404.html` 不参与。
 * @throws 找不到任何 HTML 时抛错，提示先执行 `just _build`（退出码 1）。
 */
async function collectDistIds(): Promise<Map<string, Set<string>>> {
  const ids = new Map<string, Set<string>>();
  let found = false;
  for await (
    const entry of walk(distRoot, {
      includeDirs: false,
      exts: [".html"],
    })
  ) {
    found = true;
    const path = relative(distRoot, entry.path).split("\\").join("/");
    if (path === "404.html") continue;
    const html = await Deno.readTextFile(entry.path);
    ids.set(
      path,
      new Set([...html.matchAll(/\bid="([^"]+)"/g)].map((match) => match[1])),
    );
  }
  if (!found) {
    throw new Error("找不到构建产物 dist/，请先执行 `just _build`");
  }
  return ids;
}

/**
 * 源 Markdown 的相对路径 → 构建产物里的 HTML 相对路径。
 *
 * @param page 相对 `docs/` 的 Markdown 路径，如 `guide/index.md`。
 * @returns 相对 `dist/` 的 HTML 路径，如 `guide/index.html`。
 */
function distPathOf(page: string): string {
  if (page === "index.md") return "index.html";
  if (page.endsWith("/index.md")) {
    return page.slice(0, -"index.md".length) + "index.html";
  }
  return page.replace(/\.md$/, ".html");
}

/** 本轮检查的输入：正式正文页列表、产物锚点表与各页正文缓存。 */
const pages = await collectPages();
const distIds = await collectDistIds();
const texts = new Map<string, string>();
for (const page of pages) texts.set(page, await Deno.readTextFile(page));

/**
 * 校验单个链接目标。
 *
 * 带协议或 `//` 开头的外链直接跳过；其余依次检查路径是否指向 `archive/` 归档、
 * 目标文件是否存在（`.md` / `.html` / 目录三种写法各自展开候选），最后把锚点
 * 对照构建产物里真实存在的 `id`。
 *
 * @param target 链接原文，可带 `#锚点` 与 `?查询串`。
 * @param source 出现该链接的源文件绝对路径，相对链接按它的所在目录解析。
 * @param asset 为 `true` 时按静态资源处理：允许回退到 `public/`，且不校验锚点。
 */
async function check(
  target: string,
  source: string,
  asset = false,
): Promise<void> {
  if (/^(?:[a-z][a-z+.-]*:|\/\/)/i.test(target)) return;
  const [rawPath, anchor] = target.split("#");
  const clean = decodeURIComponent(rawPath.split("?")[0]);
  let path = clean.startsWith("/")
    ? join(docsRoot, clean)
    : resolve(dirname(source), clean || source);
  if (!clean) path = source;

  if (path.includes("/archive/")) {
    errors.push(`${relative(docsRoot, source)} -> 链接进归档旧站 ${target}`);
    return;
  }

  const candidates = asset
    ? [path, join(docsRoot, "public", clean)]
    : extname(path) === ".md"
    ? [path]
    : extname(path) === ".html"
    ? [path.slice(0, -5) + ".md"]
    : [path + ".md", join(path, "index.md")];

  const existing: string[] = [];
  for (const candidate of candidates) {
    if (await isFile(candidate)) existing.push(candidate);
  }
  if (!existing.length) {
    errors.push(`${relative(docsRoot, source)} -> missing ${target}`);
    return;
  }

  if (!anchor || asset) return;
  const page = relative(docsRoot, existing[0]).split("\\").join("/");
  const ids = distIds.get(distPathOf(page));
  if (!ids) {
    errors.push(`${relative(docsRoot, source)} -> 构建产物缺少页面 ${page}`);
    return;
  }
  if (!ids.has(decodeURIComponent(anchor))) {
    errors.push(`${relative(docsRoot, source)} -> missing anchor ${target}`);
  }
}

// 逐页扫描正文：链接在剔除代码围栏后检查，片段导入则单独查源文件与围栏。
for (const [page, text] of texts) {
  const withoutCode = text.replace(/^ *`{3}[\s\S]*?^ *`{3}.*$/gm, "");
  for (
    const match of withoutCode.matchAll(
      /(!?)\[[^\]]*\]\(([^)\s]+)(?:\s+[^)]*)?\)/g,
    )
  ) {
    await check(match[2], page, match[1] === "!");
  }
  for (const match of text.matchAll(/^<<<\s+@\/([^\s#{]+)(?:[#{].*)?$/gm)) {
    if (!(await isFile(join(docsRoot, match[1])))) {
      errors.push(`${relative(docsRoot, page)} -> missing snippet ${match[1]}`);
    }
  }
  // 逐行跟踪围栏开合：围栏里的 `<<<` 不会被 VitePress 展开，单独报错。
  let fenced = false;
  for (const [index, line] of text.split("\n").entries()) {
    if (/^ {0,3}(?:`{3,}|~{3,})/.test(line)) {
      fenced = !fenced;
      continue;
    }
    if (fenced && line.trim().startsWith("<<<")) {
      errors.push(
        `${relative(docsRoot, page)}:${
          index + 1
        } -> 片段导入被代码围栏包裹，VitePress 不会展开`,
      );
    }
  }
}

// 配置里用字面 `link:` 登记的页面逐个校验，同时记下路由用于孤儿页检查。
const config = await Deno.readTextFile(configPath);
const registered = new Set<string>();
for (const match of config.matchAll(/\blink:\s*["']([^"']+)["']/g)) {
  await check(match[1], join(docsRoot, "index.md"));
  registered.add(match[1].split("#")[0].replace(/\/$/, ""));
}
// `logo` / `href` 指向 `/…` 的静态资源，按资源规则（允许 `public/` 回退）校验。
for (const match of config.matchAll(/\b(?:logo|href):\s*["'](\/[^"']+)["']/g)) {
  await check(match[1], join(docsRoot, "index.md"), true);
}

// 除 `api/` 生成页与首页外，每个页面都要有对应的 `link:` 登记，否则算孤儿页。
for (const page of pages) {
  const path = relative(docsRoot, page).split("\\").join("/");
  if (path.startsWith("api/") || path === "index.md") continue;
  const route = "/" +
    path
      .replace(/\.md$/, "")
      .replace(/(?:^|\/)index$/, "")
      .replace(/\/$/, "");
  if (!registered.has(route)) {
    errors.push(`${path} -> not registered in .vitepress/config.mts`);
  }
}

// `public/katex.min.css` 里 `url()` 引用的字体文件必须存在（允许 `public/` 回退）。
const katexCss = await Deno.readTextFile(
  join(docsRoot, "public/katex.min.css"),
);
for (const match of katexCss.matchAll(/url\(["']?([^)"']+)["']?\)/g)) {
  await check(match[1], join(docsRoot, "public/katex.min.css"), true);
}

// 有失败就整体抛出（退出码 1）；全部通过时打印统计并退出 0。
if (errors.length) throw new Error(errors.join("\n"));
console.log(
  `Checked ${pages.length} formal pages: links, anchors, resources and snippet sources.`,
);

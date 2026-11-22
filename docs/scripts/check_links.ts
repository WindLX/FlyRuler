/**
 * 校验文档站的链接、锚点、片段来源与导航登记。
 *
 * 职责：死链由 VitePress 构建负责；本脚本负责构建产物能查、源码查不了的部分：
 * 1. 链接目标（相对路径、根路径、`.md` / `.html` / 目录三种写法）；
 * 2. 锚点：对照 `dist/**\/*.html` 里真实存在的 `id`，而不是源码渲染结果；
 * 3. `<<< @/…` 引入的片段源文件存在，且没有被代码围栏包裹——VitePress 的片段
 *    导入必须裸写在正文里，一旦放进 ``` 围栏就只会原样输出字面文本，不会展开；
 * 4. 图片资源（含 `public/` 回退）与 `public/katex.min.css` 的 `url()`；
 * 5. 产物侧栏中的当前页唯一、高亮与翻页不跨栏目；
 * 6. 正文不得链接进 `archive/`。
 *
 * 除 `docs/` 自己的页面外，脚本还扫描子模块里的文档事实源（见 `extraRoots`）：
 * 这些页面通过根站的 `<!--@include-->` 壳页在站点上呈现，因此链接按其在站点里的
 * 位置解析，并要求同名壳页存在。
 *
 * 用法：`deno task test-links`（需要先执行 `just _build` 生成 `dist/`）。
 * 退出码：全部通过打印 `Checked N formal pages: …` 并退出 0；任一规则不满足时把
 * 所有失败行聚合成一条错误抛出，Deno 以退出码 1 结束。
 */

import { walk } from "@std/fs/walk";
import { dirname, extname, join, relative, resolve } from "@std/path";

/** 文档站根目录，即本脚本所在 `scripts/` 的上一级。 */
const docsRoot = resolve(import.meta.dirname!, "..");
/** 仓库根目录，用于定位子模块里的文档事实源。 */
const repoRoot = resolve(docsRoot, "..");
/** VitePress 构建产物目录，锚点与页面存在性都对照它检查。 */
const distRoot = join(docsRoot, ".vitepress/dist");
/** VitePress 配置路径，用于核对页面是否已登记进导航。 */
const configPath = join(docsRoot, ".vitepress/config.mts");
/** 不参与扫描的目录：依赖、站点配置与产物、静态资源与脚本。 */
const skippedDirs = [
  "node_modules",
  ".vitepress",
  "public",
  "scripts",
].map((name) => new RegExp(join(docsRoot, name)));
/** 不参与扫描的页面：面向维护者的说明，不属于正式正文。 */
const skippedPages = new Set(["AGENTS.md", "README.md"]);

/**
 * `docs/` 之外的文档扫描根：`dir` 是事实源目录，`mount` 是它在站点里的路由前缀。
 *
 * 目录不存在时（子模块未初始化）跳过，并在结尾统计里说明，不当作失败。
 */
const extraRoots = [
  {
    dir: join(repoRoot, "models/fr_quad/docs/guide"),
    mount: "guide/components/quad",
  },
  {
    dir: join(repoRoot, "models/fr_quad/docs/dev"),
    mount: "dev/components/quad",
  },
  {
    dir: join(repoRoot, "models/fr_f16/docs/guide"),
    mount: "guide/components/f16",
  },
  {
    dir: join(repoRoot, "models/fr_f16/docs/dev"),
    mount: "dev/components/f16",
  },
  {
    dir: join(repoRoot, "models/fr_gtm/docs/guide"),
    mount: "guide/components/gtm",
  },
  {
    dir: join(repoRoot, "models/fr_gtm/docs/dev"),
    mount: "dev/components/gtm",
  },
  {
    dir: join(repoRoot, "packages/fly_stick/docs/guide"),
    mount: "guide/components/fly_stick",
  },
  {
    dir: join(repoRoot, "packages/fly_stick/docs/dev"),
    mount: "dev/components/fly_stick",
  },
  {
    dir: join(repoRoot, "packages/fly_ruler_proto/docs/guide"),
    mount: "guide/components/proto",
  },
  {
    dir: join(repoRoot, "packages/fly_ruler_proto/docs/dev"),
    mount: "dev/components/proto",
  },
  {
    dir: join(repoRoot, "packages/fly_ruler_ros2/docs/guide"),
    mount: "guide/components/ros2",
  },
  {
    dir: join(repoRoot, "packages/fly_ruler_ros2/docs/dev"),
    mount: "dev/components/ros2",
  },
];

/** 参与检查的页面：文件位置、站点路由与报告用的标签。 */
interface DocPage {
  /** 源文件绝对路径。 */
  file: string;
  /** 相对 `docs/` 的站点路径，如 `guide/components/fly_stick/01-install.md`。 */
  sitePath: string;
  /** 报告里显示的路径，子模块页面相对仓库根。 */
  label: string;
  /** 是否位于 `docs/` 内（只有这些页面参加孤儿页检查）。 */
  inDocs: boolean;
}

/** 收集到的失败信息，末尾统一抛出。 */
const errors: string[] = [];
/** 记录未找到的额外扫描根，用于结尾统计。 */
const absentExtraRoots: string[] = [];

/** 判断路径是否存在且为普通文件；不存在返回 `false`，其它错误继续抛出。 */
async function isFile(path: string): Promise<boolean> {
  try {
    return (await Deno.stat(path)).isFile;
  } catch (error) {
    if (error instanceof Deno.errors.NotFound) return false;
    throw error;
  }
}

/** 判断路径是否存在且为目录；不存在返回 `false`，其它错误继续抛出。 */
async function isDir(path: string): Promise<boolean> {
  try {
    return (await Deno.stat(path)).isDirectory;
  } catch (error) {
    if (error instanceof Deno.errors.NotFound) return false;
    throw error;
  }
}

/**
 * 递归收集正式正文页（`.md`），跳过 `skippedDirs`、`skippedPages` 与不存在的额外根。
 *
 * @returns 按站点路径排序的页面列表。
 */
async function collectPages(): Promise<DocPage[]> {
  const pages: DocPage[] = [];
  for await (
    const entry of walk(docsRoot, {
      includeDirs: false,
      skip: skippedDirs,
    })
  ) {
    if (!entry.name.endsWith(".md") || skippedPages.has(entry.name)) continue;
    pages.push({
      file: entry.path,
      sitePath: relative(docsRoot, entry.path).split("\\").join("/"),
      label: relative(docsRoot, entry.path).split("\\").join("/"),
      inDocs: true,
    });
  }
  for (const root of extraRoots) {
    if (!(await isDir(root.dir))) {
      absentExtraRoots.push(root.mount);
      continue;
    }
    for await (
      const entry of walk(root.dir, { includeDirs: false, exts: [".md"] })
    ) {
      pages.push({
        file: entry.path,
        sitePath: `${root.mount}/${
          relative(root.dir, entry.path).split("\\").join("/")
        }`,
        label: relative(repoRoot, entry.path).split("\\").join("/"),
        inDocs: false,
      });
    }
  }
  return pages.sort((a, b) => a.sitePath.localeCompare(b.sitePath));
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
 * 源 Markdown 的站点路径 → 构建产物里的 HTML 相对路径。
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
for (const page of pages) {
  texts.set(page.file, await Deno.readTextFile(page.file));
}

/** 首页条目，用于校验配置里的 `link:` 与静态资源。 */
const indexPage: DocPage = {
  file: join(docsRoot, "index.md"),
  sitePath: "index.md",
  label: "index.md",
  inDocs: true,
};

/**
 * 校验单个链接目标。
 *
 * 带协议或 `//` 开头的外链直接跳过；其余依次检查路径是否指向 `archive/` 归档、
 * 目标文件是否存在（`.md` / `.html` / 目录三种写法各自展开候选），最后把锚点
 * 对照构建产物里真实存在的 `id`。相对链接按来源页在站点里的位置解析，子模块
 * 事实源因此指向的是根站的壳页。
 *
 * @param target 链接原文，可带 `#锚点` 与 `?查询串`。
 * @param page 出现该链接的页面。
 * @param asset 为 `true` 时按静态资源处理：允许回退到 `public/`，且不校验锚点。
 */
async function check(
  target: string,
  page: DocPage,
  asset = false,
): Promise<void> {
  if (/^(?:[a-z][a-z+.-]*:|\/\/)/i.test(target)) return;
  const [rawPath, anchor] = target.split("#");
  const clean = decodeURIComponent(rawPath.split("?")[0]);
  const siteDir = join(docsRoot, dirname(page.sitePath));
  const path = clean.startsWith("/")
    ? join(docsRoot, clean)
    : clean
    ? resolve(siteDir, clean)
    : join(docsRoot, page.sitePath);

  if (path.includes("/archive/")) {
    errors.push(`${page.label} -> 链接进归档旧站 ${target}`);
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
    errors.push(`${page.label} -> missing ${target}`);
    return;
  }

  if (!anchor || asset) return;
  const targetPath = relative(docsRoot, existing[0]).split("\\").join("/");
  const ids = distIds.get(distPathOf(targetPath));
  if (!ids) {
    errors.push(`${page.label} -> 构建产物缺少页面 ${targetPath}`);
    return;
  }
  if (!ids.has(decodeURIComponent(anchor))) {
    errors.push(`${page.label} -> missing anchor ${target}`);
  }
}

// 逐页扫描正文：链接在剔除代码围栏后检查，片段导入则单独查源文件与围栏。
for (const page of pages) {
  const text = texts.get(page.file)!;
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
      errors.push(`${page.label} -> missing snippet ${match[1]}`);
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
        `${page.label}:${
          index + 1
        } -> 片段导入被代码围栏包裹，VitePress 不会展开`,
      );
    }
  }
}

// 检查产物，不要求导航链接以某种语法写在某个配置文件中。
const config = await Deno.readTextFile(configPath);
for (const match of config.matchAll(/\b(?:logo|href):\s*["'](\/[^"']+)["']/g)) {
  await check(match[1], indexPage, true);
}
// 从读者真正看到的首页和顶栏进入集成手册，不依赖配置文件的写法。
const integrations = ["proto", "fly_stick", "ros2"].map((slug) =>
  "/guide/components/" + slug
);
const home = await Deno.readTextFile(join(distRoot, "index.html"));
const topNav =
  home.match(/<nav\b[^>]*aria-label="Main Navigation"[^>]*>([\s\S]*?)<\/nav>/)
    ?.[1] ?? "";
const content = home.split('id="VPContent"')[1] ?? "";
for (const route of integrations) {
  for (const [label, region] of [["顶栏", topNav], ["首页正文", content]]) {
    if (!region.includes(`href="${route}.html"`)) {
      errors.push(`${label} -> 无法直达 ${route}`);
    }
  }
}
const navTargets = new Set<string>();
for (const page of pages) {
  if (!page.inDocs || page.sitePath === "index.md") continue;
  const html = await Deno.readTextFile(
    join(distRoot, distPathOf(page.sitePath)),
  );
  const route = "/" + distPathOf(page.sitePath).replace(/\/index\.html$/, "/");
  const section = "/" + page.sitePath.split("/")[0] + "/";
  const sidebar =
    html.match(/<nav\b[^>]*id="VPSidebarNav"[^>]*>([\s\S]*?)<\/nav>/)?.[1] ??
      "";
  const current = [
    ...sidebar.matchAll(/<a\b[^>]*href="([^"]+)"[^>]*aria-current="page"/g),
  ].map((m) => m[1]);
  if (current.length !== 1 || current[0] !== route) {
    errors.push(
      page.label + " -> 当前页应在侧栏唯一高亮：" + current.join(", "),
    );
  }
  const manual = integrations.find((root) =>
    route === root + ".html" || route.startsWith(root + "/")
  );
  if (manual && !sidebar.includes(`href="${manual}/`)) {
    errors.push(page.label + " -> 集成手册缺少分章目录");
  }
  for (const m of sidebar.matchAll(/<a\b[^>]*href="([^"]+)"/g)) {
    navTargets.add(m[1]);
    if (
      !m[1].startsWith(section) ||
      (manual && m[1] !== manual + ".html" && !m[1].startsWith(manual + "/"))
    ) {
      errors.push(page.label + " -> 侧栏跨栏目：" + m[1]);
    }
  }
  for (
    const m of html.matchAll(/<a class="[^"]*pager-link[^"]*" href="([^"]+)"/g)
  ) {
    if (!m[1].startsWith(section) || section === "/reference/") {
      errors.push(page.label + " -> 意外翻页：" + m[1]);
    }
  }
}
for (const href of navTargets) await check(href, indexPage);

// 子模块事实源页面必须在 `docs/` 下有同名壳页，否则站点上不存在这个路由。
for (const page of pages) {
  if (page.inDocs) continue;
  if (!(await isFile(join(docsRoot, page.sitePath)))) {
    errors.push(
      `${page.label} -> missing shell page docs/${page.sitePath}`,
    );
  }
}

// `public/katex.min.css` 里 `url()` 引用的字体文件必须存在（允许 `public/` 回退）。
const katexCss = await Deno.readTextFile(
  join(docsRoot, "public/katex.min.css"),
);
for (const match of katexCss.matchAll(/url\(["']?([^)"']+)["']?\)/g)) {
  await check(match[1], indexPage, true);
}

// 有失败就整体抛出（退出码 1）；全部通过时打印统计并退出 0。
if (errors.length) throw new Error(errors.join("\n"));
const extraCount = pages.filter((page) => !page.inDocs).length;
const extraNote = absentExtraRoots.length
  ? `（未找到额外扫描根：${absentExtraRoots.join("、")}）`
  : `，其中 ${extraCount} 页来自子模块文档事实源`;
console.log(
  `Checked ${pages.length} formal pages${extraNote}: links, anchors, resources and snippet sources.`,
);

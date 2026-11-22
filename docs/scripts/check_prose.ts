/**
 * 校验正式正文的写作规则：不写文档完成状态、不自我指涉、不堆叠否定修辞、不残留 RST 语法。
 *
 * 职责：用禁用词表、否定修辞正则与 RST 残留正则扫描 `guide/`、`dev/` 与首页的
 * Markdown；生成页（`api/`）、脚本与静态资源不参与。子模块里的文档事实源
 * 通过根站壳页呈现，同样按正式正文检查。
 *
 * 用法：`deno task test-prose`。
 * 退出码：全部通过打印 `Checked N formal pages: prose rules.` 并退出 0；命中任一规则时
 * 汇总所有失败行抛出错误，Deno 以退出码 1 结束。
 */

import { walk } from "@std/fs/walk";
import { join, relative, resolve } from "@std/path";

/** 文档站根目录，即本脚本所在 `scripts/` 的上一级。 */
const docsRoot = resolve(import.meta.dirname!, "..");
/** 仓库根目录，用于定位子模块里的文档事实源。 */
const repoRoot = resolve(docsRoot, "..");
/** 不参与扫描的目录：依赖、站点配置与产物、静态资源、脚本、示例与生成的 API 页。 */
const skippedDirs = [
  "node_modules",
  ".vitepress",
  "public",
  "scripts",
  "api",
].map((name) => new RegExp(join(docsRoot, name)));
/** 不参与扫描的页面：面向维护者的说明，不属于正式正文。 */
const skippedPages = new Set(["AGENTS.md", "README.md"]);
/**
 * `docs/` 之外的正文扫描根；目录不存在时（子模块未初始化）跳过并在结尾说明。
 */
const extraRoots = [
  join(repoRoot, "models/fr_quad/docs/guide"),
  join(repoRoot, "models/fr_quad/docs/dev"),
  join(repoRoot, "models/fr_f16/docs/guide"),
  join(repoRoot, "models/fr_f16/docs/dev"),
  join(repoRoot, "models/fr_gtm/docs/guide"),
  join(repoRoot, "models/fr_gtm/docs/dev"),
  join(repoRoot, "packages/fly_stick/docs/guide"),
  join(repoRoot, "packages/fly_stick/docs/dev"),
  join(repoRoot, "packages/fly_ruler_proto/docs/guide"),
  join(repoRoot, "packages/fly_ruler_proto/docs/dev"),
  join(repoRoot, "packages/fly_ruler_ros2/docs/guide"),
  join(repoRoot, "packages/fly_ruler_ros2/docs/dev"),
];

/**
 * 禁用词表：`[词, 原因]`，按行做子串匹配。
 *
 * 三类原因依次对应过程内容（完成状态归 Itemark）、自我指涉（说明文档自身进度）
 * 与占位内容（正文只保留已完成的内容）。
 */
const banned: [string, string][] = [
  ["样板", "过程内容：完成状态归 Itemark，不写进正文"],
  ["审阅", "过程内容：完成状态归 Itemark，不写进正文"],
  ["评审", "过程内容：完成状态归 Itemark，不写进正文"],
  ["待重写", "过程内容：完成状态归 Itemark，不写进正文"],
  ["尚待", "过程内容：完成状态归 Itemark，不写进正文"],
  ["用户明确同意", "过程内容：完成状态归 Itemark，不写进正文"],
  ["本轮", "自我指涉：说明文档自身的进度"],
  ["本批", "自我指涉：说明文档自身的进度"],
  ["本页", "自我指涉：说明文档自身的进度"],
  ["占位", "占位内容：正文只保留已完成的内容"],
  ["TODO", "占位内容：正文只保留已完成的内容"],
  ["WIP", "占位内容：正文只保留已完成的内容"],
];

/** 否定修辞正则：`[模式, 原因]`，命中即报「堆叠否定修辞：直接给出结论」。 */
const rhetoric: [RegExp, string][] = [
  [/不是[^。\n]{0,24}而是/, "堆叠否定修辞：直接给出结论"],
  [/并不是[^。\n]{0,24}而是/, "堆叠否定修辞：直接给出结论"],
  [/并不等于/, "堆叠否定修辞：直接给出结论"],
];

/** RST 残留正则：`[模式, 原因]`，覆盖 RST 指令、字面块标记与 Sphinx 字段。 */
const rst: [RegExp, string][] = [
  [
    /\.\.\s*(?:note|warning|tip|important|code-block|math)::/,
    "RST 指令在 Markdown 里不会渲染，改用引用块或代码块",
  ],
  [
    /^\s*(?:Usage|Example|Examples|Args|Returns|Raises|Attributes)::\s*$/m,
    "RST 字面块标记不会渲染，改用代码块或 Google 风格 section",
  ],
  [
    /^\s*:(?:param|type|returns?|rtype)\b/m,
    "Sphinx 字段不会渲染，改用 Google 风格 section",
  ],
];

/** 待扫描的正文页：`[绝对路径, 报告标签]`，按路径排序。 */
const pages: [string, string][] = [];
const absentExtraRoots: string[] = [];
for await (
  const entry of walk(docsRoot, {
    includeDirs: false,
    skip: skippedDirs,
  })
) {
  if (!entry.name.endsWith(".md") || skippedPages.has(entry.name)) continue;
  const label = relative(docsRoot, entry.path).split("\\").join("/");
  pages.push([entry.path, label]);
}
for (const root of extraRoots) {
  try {
    if (!(await Deno.stat(root)).isDirectory) {
      throw new Deno.errors.NotFound("");
    }
  } catch (error) {
    if (error instanceof Deno.errors.NotFound) {
      absentExtraRoots.push(relative(repoRoot, root));
      continue;
    }
    throw error;
  }
  for await (
    const entry of walk(root, { includeDirs: false, exts: [".md"] })
  ) {
    pages.push([
      entry.path,
      relative(repoRoot, entry.path).split("\\").join("/"),
    ]);
  }
}
pages.sort((a, b) => a[1].localeCompare(b[1]));

/** 收集到的失败信息，末尾统一抛出。 */
const errors: string[] = [];
// 禁用词与否定修辞按行检查，RST 残留按整页检查。
for (const [page, label] of pages) {
  const text = await Deno.readTextFile(page);
  for (const [index, line] of text.split("\n").entries()) {
    for (const [word, reason] of banned) {
      if (line.includes(word)) {
        errors.push(`${label}:${index + 1} 使用了「${word}」—— ${reason}`);
      }
    }
    for (const [pattern, reason] of rhetoric) {
      if (pattern.test(line)) {
        errors.push(`${label}:${index + 1} 命中 ${pattern} —— ${reason}`);
      }
    }
  }
  for (const [pattern, reason] of rst) {
    if (pattern.test(text)) {
      errors.push(`${label} 命中 ${pattern} —— ${reason}`);
    }
  }
}

// 有失败就整体抛出（退出码 1）；全部通过时打印统计并退出 0。
if (errors.length) throw new Error(errors.join("\n"));
const extraNote = absentExtraRoots.length
  ? `（未找到额外扫描根：${absentExtraRoots.join("、")}）`
  : "";
console.log(
  `Checked ${pages.length} formal pages${extraNote}: prose rules.`,
);

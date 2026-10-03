/**
 * 视图持久化：按数据目录散列保存当前 `PlotView`，并支持把视图另存为具名模板。
 *
 * 落盘位置分两处：
 * - 当前视图快照放在缓存工作区目录（`getWorkspaceDir()`）；
 * - 具名模板放在 `<dataDir>/workspaces/`，文件名
 *   `<dataDirSha1 前 12 位>.template-<slug>.view-v1.json`，只存视图、不存数据源绑定。
 *
 * 旧版快照（未带版本号的文件）只做检测、原样保留，不迁移也不删除。
 */
import { join, normalize, SEPARATOR } from "@std/path";
import { ZodError } from "zod";
import { getWorkspaceDir } from "./cache.ts";
import { parsePlotView } from "../src/types/view.ts";
import type { PlotView, WorkspaceLoad } from "../src/types/index.ts";
import {
  createHttpError,
  parseArtifactRoots,
  templateFileSchema,
  type TemplateRecord,
  type TemplateSummary,
} from "./schema.ts";

/** 模板文件名中「具名 slug」之前的分隔段。 */
const TEMPLATE_MARKER = ".template-";

/** 视图快照（含模板文件）的固定后缀。 */
const VIEW_SUFFIX = ".view-v1.json";

/** slug 中允许保留的字符：ASCII 小写字母、数字与 CJK 文字。 */
const SLUG_ALLOWED =
  /[^a-z0-9\p{Script=Han}\p{Script=Hiragana}\p{Script=Katakana}\p{Script=Hangul}]+/gu;

/**
 * 把模板名规范化为落盘 slug。
 *
 * 规则：保留 CJK 与 `[a-z0-9]`，其余字符一律替换为 `-`，合并连续 `-`，转小写，
 * 去掉首尾 `-`；结果为空时回退为 `template`。
 *
 * @param name 用户输入的模板名。
 * @returns 可用于文件名的 slug。
 */
export function slugifyTemplateName(name: string): string {
  const slug = name
    .toLowerCase()
    .replace(SLUG_ALLOWED, "-")
    .replace(/-{2,}/g, "-")
    .replace(/^-+|-+$/g, "");
  return slug || "template";
}

/**
 * 创建视图与模板存储。
 *
 * @param rootDir 工作区根目录，用于探测旧版 `.runtime/workspaces` 快照。
 * @param dataDir 数据目录；其 SHA-1 前 12 位作为文件名前缀，模板也落在它下面的 `workspaces/`。
 * @returns 视图读写与模板管理接口。
 */
export async function createWorkspaceStore(rootDir: string, dataDir: string) {
  const hash = await crypto.subtle.digest(
    "SHA-1",
    new TextEncoder().encode(dataDir),
  );
  const id = Array.from(
    new Uint8Array(hash),
    (b) => b.toString(16).padStart(2, "0"),
  ).join("").slice(0, 12);
  const workspacePath = join(getWorkspaceDir(), `${id}${VIEW_SUFFIX}`);
  // 模板落在数据目录下，随数据集一起搬运，而不是放在进程级缓存里。
  const templateDir = join(dataDir, "workspaces");
  const templatePrefix = `${id}${TEMPLATE_MARKER}`;

  /**
   * 校验 slug 并解析出模板文件绝对路径。
   *
   * @param slug 模板 slug（来自模板名派生或客户端查询参数）。
   * @returns 模板文件绝对路径。
   * @throws 当 slug 含路径分隔符或父子目录引用时抛 400。
   */
  function templatePath(slug: string): string {
    // 控制字符与路径分隔符都不会出现在 slug 里，一旦出现就按非法输入拒绝。
    const hasControlCharacter = [...slug].some((ch) => ch.charCodeAt(0) < 0x20);
    if (
      !slug || slug === "." || slug === ".." || /[/\\]/.test(slug) ||
      hasControlCharacter
    ) {
      throw createHttpError(400, `Invalid template slug: ${slug}`);
    }
    const path = join(templateDir, `${templatePrefix}${slug}${VIEW_SUFFIX}`);
    if (!normalize(path).startsWith(normalize(templateDir) + SEPARATOR)) {
      throw createHttpError(
        400,
        "Template path escapes the workspace directory",
      );
    }
    return path;
  }

  /**
   * 读取模板文件的保存时间。
   *
   * @param path 模板文件绝对路径。
   * @returns ISO 8601 字符串；文件系统不提供 mtime 时回退为当前时间。
   */
  async function templateSavedAt(path: string): Promise<string> {
    const info = await Deno.stat(path);
    return (info.mtime ?? new Date()).toISOString();
  }

  /**
   * 严格读取模板文件。
   *
   * @param path 模板文件绝对路径。
   * @returns 模板名、图表数量与视图；文件缺失时返回 `null`。
   * @throws JSON 语法错误或结构不符合 `templateFileSchema` 时抛错。
   */
  async function readTemplateFile(path: string) {
    let raw: string;
    try {
      raw = await Deno.readTextFile(path);
    } catch (error: unknown) {
      if (error instanceof Deno.errors.NotFound) return null;
      throw error;
    }
    const parsed = templateFileSchema.parse(JSON.parse(raw));
    return {
      name: parsed.name,
      chartCount: parsed.view.charts.length,
      view: parsed.view,
    };
  }

  /**
   * 宽松读取模板元信息：损坏的文件仍保留在列表中，只是回退为 slug 且图表数为 0。
   *
   * @param path 模板文件绝对路径。
   * @param slug 由文件名解析出的 slug，用作回退名。
   * @returns 模板名与图表数量。
   */
  async function readTemplateInfo(
    path: string,
    slug: string,
  ): Promise<{ name: string; chartCount: number }> {
    try {
      const file = await readTemplateFile(path);
      return file ?? { name: slug, chartCount: 0 };
    } catch (error: unknown) {
      if (error instanceof SyntaxError || error instanceof ZodError) {
        return { name: slug, chartCount: 0 };
      }
      throw error;
    }
  }

  /**
   * 读取当前数据目录对应的视图快照。
   *
   * @returns 视图与提示；无快照时 `view` 为 `null`。
   */
  async function load(): Promise<WorkspaceLoad> {
    try {
      return {
        view: parsePlotView(JSON.parse(await Deno.readTextFile(workspacePath))),
        warnings: [],
      };
    } catch (error) {
      if (!(error instanceof Deno.errors.NotFound)) throw error;
    }
    for (
      const oldPath of [
        join(getWorkspaceDir(), `${id}.json`),
        join(rootDir, ".runtime", "workspaces", `${id}.json`),
      ]
    ) {
      try {
        await Deno.stat(oldPath);
        return {
          view: null,
          warnings: [
            `Legacy workspace is incompatible and was preserved: ${oldPath}`,
          ],
        };
      } catch (error) {
        if (!(error instanceof Deno.errors.NotFound)) throw error;
      }
    }
    return { view: null, warnings: [] };
  }

  /**
   * 保存当前视图快照。
   *
   * `PlotView` 的共享类型尚未包含 `artifactRoots`，但落盘时必须单独保留，
   * 否则前端写入的每源产物根会在下一次读取时丢失。
   *
   * @param input 视图对象，经 `parsePlotView` 校验。
   * @returns 校验后的视图。
   */
  async function save(input: unknown): Promise<PlotView> {
    const view = parsePlotView(input);
    const artifactRoots = parseArtifactRoots(input);
    const payload = Object.keys(artifactRoots).length > 0
      ? { ...view, artifactRoots }
      : view;
    await Deno.mkdir(getWorkspaceDir(), { recursive: true });
    await Deno.writeTextFile(
      workspacePath,
      JSON.stringify(payload, null, 2) + "\n",
    );
    return view;
  }

  /**
   * 读取快照文件里的每数据源产物根覆盖。
   *
   * 直接读原始 JSON，而不经过 `parsePlotView`（该函数会丢弃未知字段）。
   *
   * @returns `sourceId` 到产物根目录的映射；文件缺失时返回空对象。
   */
  async function loadArtifactRoots(): Promise<Record<string, string>> {
    try {
      return parseArtifactRoots(
        JSON.parse(await Deno.readTextFile(workspacePath)),
      );
    } catch (error: unknown) {
      if (error instanceof Deno.errors.NotFound) {
        return {};
      }
      throw error;
    }
  }

  /**
   * 列出当前数据目录下的全部模板。
   *
   * @returns 按 `savedAt` 倒序排列的模板摘要；目录不存在时返回空数组。
   */
  async function listTemplates(): Promise<TemplateSummary[]> {
    const names: string[] = [];
    try {
      for await (const entry of Deno.readDir(templateDir)) {
        names.push(entry.name);
      }
    } catch (error: unknown) {
      if (error instanceof Deno.errors.NotFound) {
        return [];
      }
      throw error;
    }

    const templates: TemplateSummary[] = [];
    for (const name of names) {
      if (!name.startsWith(templatePrefix) || !name.endsWith(VIEW_SUFFIX)) {
        continue;
      }
      const slug = name.slice(templatePrefix.length, -VIEW_SUFFIX.length);
      const path = join(templateDir, name);
      const info = await readTemplateInfo(path, slug);
      templates.push({
        slug,
        name: info.name,
        savedAt: await templateSavedAt(path),
        chartCount: info.chartCount,
      });
    }
    // 最近保存的排在前面；同一时间戳时用 slug 兜底，保证顺序稳定。
    templates.sort((left, right) =>
      right.savedAt.localeCompare(left.savedAt) ||
      left.slug.localeCompare(right.slug)
    );
    return templates;
  }

  /**
   * 读取单个模板。
   *
   * @param slug 模板 slug。
   * @returns 模板记录；文件缺失时返回 `null`；结构非法时抛错。
   */
  async function loadTemplate(slug: string): Promise<TemplateRecord | null> {
    const path = templatePath(slug);
    const file = await readTemplateFile(path);
    if (!file) return null;
    return {
      slug,
      name: file.name,
      savedAt: await templateSavedAt(path),
      chartCount: file.chartCount,
      view: file.view,
    };
  }

  /**
   * 把当前视图另存为具名模板（只存视图，不存数据源绑定）。
   *
   * `artifactRoots` 属于数据源绑定，落盘前剥离；同名冲突依次追加 `-2`、`-3` 尾缀。
   *
   * @param name 模板名，用于派生落盘 slug。
   * @param input 视图对象，落盘前经 `parsePlotView` 校验。
   * @returns 新模板的摘要，可直接回给前端列表。
   */
  async function saveTemplate(
    name: string,
    input: unknown,
  ): Promise<TemplateSummary> {
    const view = parsePlotView(input);
    const base = slugifyTemplateName(name);
    await Deno.mkdir(templateDir, { recursive: true });

    // 同名冲突时找第一个未被占用的 `-<n>` 尾缀。
    let slug = base;
    for (let attempt = 2; attempt < 1000; attempt += 1) {
      try {
        await Deno.stat(templatePath(slug));
      } catch (error: unknown) {
        if (error instanceof Deno.errors.NotFound) break;
        throw error;
      }
      slug = `${base}-${attempt}`;
    }
    const path = templatePath(slug);

    // 模板只存视图本身：`artifactRoots` 是数据源绑定，不随模板落盘。
    const payload = { version: 1 as const, name, view };
    await Deno.writeTextFile(path, JSON.stringify(payload, null, 2) + "\n");
    return {
      slug,
      name,
      savedAt: await templateSavedAt(path),
      chartCount: view.charts.length,
    };
  }

  /**
   * 删除单个模板。
   *
   * @param slug 模板 slug。
   * @returns 是否实际删除，以及模板文件路径。
   */
  async function removeTemplate(
    slug: string,
  ): Promise<{ removed: boolean; path: string }> {
    const path = templatePath(slug);
    try {
      await Deno.remove(path);
      return { removed: true, path };
    } catch (error: unknown) {
      if (error instanceof Deno.errors.NotFound) {
        return { removed: false, path };
      }
      throw error;
    }
  }

  return {
    workspacePath,
    templateDir,
    load,
    save,
    loadArtifactRoots,
    listTemplates,
    loadTemplate,
    saveTemplate,
    removeTemplate,
  };
}

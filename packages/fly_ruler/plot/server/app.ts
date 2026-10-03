/**
 * Hono 应用装配：注册 `fr-plot` 的 REST/SSE 路由、静态产物服务、SPA 回退与统一错误处理，
 * 并把数据目录、工作区存储与 SSE 广播句柄交给调用方。
 *
 * 错误契约：请求级问题（缺参数、zod 校验失败、JSON 语法错误、未知数据源或模板）
 * 一律 4xx + `{ detail }`；只有未预期的服务端故障才是 500。
 */
import { Hono } from "hono";
import type { Context } from "hono";
import { join } from "@std/path";
import { ZodError } from "zod";
import { createDataAccess } from "./data.ts";
import { createWorkspaceStore } from "./workspace.ts";
import { collectContext, resolveView } from "./view.ts";
import { DEFAULT_SCRIPT_TIMEOUT_MS, executeScript } from "./script.ts";
import { exportPython } from "./export.ts";
import { clearCache } from "./cache.ts";
import {
  type ArtifactLookup,
  collectArtifactPorts,
  resolveArtifact,
} from "./artifact.ts";
import {
  createHttpError,
  exportRequestSchema,
  parseArtifactRoots,
  scriptRunRequestSchema,
  type ScriptRunResult,
  templateSaveRequestSchema,
} from "./schema.ts";

/**
 * 把每数据源产物根合并回已经解析过的视图。
 *
 * `resolveView` 内部会调用共享的 `parsePlotView`，而 `plotViewSchema` 尚未声明
 * `artifactRoots`，未知字段会被丢弃。因此必须在解析之后单独补回，否则前端保存的
 * 每源产物根既不会落盘，也不会随 GET 返回。
 *
 * @param view 已解析的视图对象。
 * @param roots `sourceId` 到产物根目录的映射。
 * @returns 映射非空时返回带 `artifactRoots` 的新对象，否则原样返回。
 */
function withArtifactRoots<T extends object>(
  view: T,
  roots: Record<string, string>,
): T {
  if (Object.keys(roots).length === 0) return view;
  return { ...view, artifactRoots: roots };
}

/**
 * 创建 `fr-plot` 应用所需的运行参数。
 */
type PlotApplicationOptions = {
  /** 挂载的数据目录，递归扫描 `.parquet` 与同名 `_metadata.json`。 */
  dataDir: string;
  /** 工作区快照兜底目录；`dist/` 缺失时也用它推导产物路径。 */
  rootDir: string;
  /** 监听地址（当前仅用于对外契约，实际监听由 `server/cli.ts` 的 `Deno.serve` 完成）。 */
  host: string;
  /** 监听端口（同上，仅作对外契约）。 */
  port: number;
  /** 开发模式：静态资源加 `Cache-Control: no-store`，错误响应附带 `stack`。 */
  dev?: boolean;
  /** 前端产物目录，默认取 `import.meta.dirname/../dist`，退回 `rootDir/dist`；测试可注入临时目录。 */
  distDir?: string;
  /** 启动时执行的本地 TS 视图脚本。 */
  script?: string;
  /** `--artifact` 指定的产物根，作为所有数据源的默认产物解析目录。 */
  artifact?: string;
  /** 单次脚本执行的默认超时（毫秒），可被请求体的 `timeoutMs` 覆盖。 */
  scriptTimeout?: number;
};

/**
 * 通过 SSE 推送给前端的同步事件。
 */
type SyncEvent = {
  /** 数据目录内容变化，前端应重新拉取目录。 */
  type: "catalogChanged";
  sources: string[];
};

/** `/api/script/startup` 的启动脚本状态。 */
type StartupState = { path?: string; error?: string } & ScriptRunResult;

/** 静态资源扩展名到 `Content-Type` 的映射。 */
const MIME_TYPES: Record<string, string> = {
  ".html": "text/html",
  ".js": "application/javascript",
  ".mjs": "application/javascript",
  ".css": "text/css",
  ".json": "application/json",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
  ".woff": "font/woff",
  ".woff2": "font/woff2",
  ".ttf": "font/ttf",
};

/**
 * 把异常映射为 HTTP 状态码。
 *
 * zod 校验失败与 JSON 语法错误都算客户端问题；其余优先沿用错误自带的
 * `statusCode`，没有才回退 500。
 *
 * @param error 捕获到的异常。
 * @returns HTTP 状态码。
 */
function errorStatus(error: unknown): number {
  if (error instanceof ZodError || error instanceof SyntaxError) {
    return 400;
  }
  const status = (error as { statusCode?: unknown }).statusCode;
  return typeof status === "number" ? status : 500;
}

/**
 * 把异常渲染为统一错误体里的 `detail` 文本。
 *
 * @param error 捕获到的异常。
 * @returns 人类可读的错误信息；zod 错误展开为逐字段说明。
 */
function errorDetail(error: unknown): string {
  if (error instanceof ZodError) {
    return error.issues
      .map((issue) => {
        const path = issue.path.join(".");
        return path ? `${path}: ${issue.message}` : issue.message;
      })
      .join("; ");
  }
  return error instanceof Error ? error.message : String(error);
}

/**
 * 创建 `fr-plot` 的 Hono 应用实例并完成数据访问与工作区存储的装配。
 *
 * 路由分三部分：`/api/*` 提供健康检查、目录/结构读取、曲线查询、产物关联、模板管理、
 * 工作区读写与缓存清理；`/api/events` 是 SSE 长连接；其余路径走静态产物服务，
 * 未命中再由 `notFound` 回退到 SPA 入口。
 *
 * @param options 运行参数，见 `PlotApplicationOptions`。
 * @returns `app` 为 Hono 实例；`dataDir` 是生效的数据目录；`broadcast` 用于向 SSE 客户端推送
 * `SyncEvent`；`close` 关闭所有 SSE 连接并释放 DuckDB 连接。
 */
export async function createPlotApplication({
  dataDir,
  rootDir,
  host: _host,
  port: _port,
  dev = false,
  distDir,
  script,
  artifact,
  scriptTimeout = DEFAULT_SCRIPT_TIMEOUT_MS,
}: PlotApplicationOptions) {
  const app = new Hono();
  const dataAccess = await createDataAccess(dataDir);
  const workspaceStore = await createWorkspaceStore(rootDir, dataDir);
  const clients = new Set<ReadableStreamDefaultController>();
  const encoder = new TextEncoder();
  let startup: StartupState = {};
  if (script) {
    try {
      startup = {
        path: script,
        ...(await executeScript(script, await collectContext(dataAccess), {
          timeoutMs: scriptTimeout,
        })),
      };
    } catch (error: unknown) {
      startup = {
        path: script,
        error: errorDetail(error),
      };
    }
  }

  /**
   * 读取必填查询参数，缺失时抛 400。
   *
   * @param c 当前请求上下文。
   * @param name 查询参数名。
   * @returns 参数值。
   */
  function requireQuery(c: Context, name: string): string {
    const value = c.req.query(name);
    if (value === undefined || value === "") {
      throw createHttpError(400, `Missing required query parameter: ${name}`);
    }
    return value;
  }

  /**
   * 组装某个数据源的产物解析输入。
   *
   * 产物根优先级：请求的 `root` 查询参数 → 已保存工作区里的 `artifactRoots[sourceId]`
   * → `--artifact` → 数据源同级 `artifacts` 约定 → 数据目录推导。列名与执行顺序优先
   * 取记录元数据。
   *
   * @param c 当前请求上下文，需带 `sourceId` 查询参数。
   * @returns 产物解析输入，附带该数据源的全部列名。
   * @throws 缺少 `sourceId` 或数据源不存在时抛 4xx。
   */
  async function buildArtifactLookup(
    c: Context,
  ): Promise<ArtifactLookup & { columns: string[] }> {
    const sourceId = requireQuery(c, "sourceId");
    const entries = await dataAccess.listFiles();
    const entry = entries.find((item) => item.id === sourceId);
    if (!entry) {
      throw createHttpError(404, `Unknown data source: ${sourceId}`);
    }

    const metadata = entry.metadata;
    const savedRoots = await workspaceStore.loadArtifactRoots();
    const override = c.req.query("root") ?? savedRoots[sourceId] ?? null;
    // 元数据里带了完整列名就直接用；否则回落到读取 Parquet 结构。
    const columns = metadata?.columns ??
      (await dataAccess.getStructure(sourceId)).columns;

    return {
      dataDir: dataAccess.dataDir,
      artifactRoot: artifact ?? null,
      override,
      sourceId,
      artifactKey: metadata?.artifact_key ??
        metadata?.compiled_model?.artifact_key ?? null,
      backend: metadata?.backend ?? metadata?.compiled_model?.backend ?? null,
      executionOrder: metadata?.execution_order ??
        metadata?.compiled_model?.execution_order ?? [],
      columns,
    };
  }

  /**
   * 向所有已连接的 SSE 客户端推送事件；写入失败的连接会被移除。
   *
   * @param payload 要推送的同步事件。
   */
  function broadcast(payload: SyncEvent) {
    const data = `data: ${JSON.stringify(payload)}\n\n`;
    const chunk = encoder.encode(data);
    for (const controller of clients) {
      try {
        controller.enqueue(chunk);
      } catch {
        clients.delete(controller);
      }
    }
  }

  const resolvedDistDir = distDir ??
    (import.meta.dirname
      ? join(import.meta.dirname, "..", "dist")
      : join(rootDir, "dist"));

  // API routes
  app.get("/api/health", (c) => {
    return c.json({
      status: "ok",
      data_dir: dataAccess.dataDir,
    });
  });

  app.get("/api/catalog", async (c) => {
    return c.json(await dataAccess.listFiles());
  });

  app.get("/api/catalog/structure", async (c) => {
    const sourceId = c.req.query("sourceId");
    if (!sourceId) {
      throw createHttpError(400, "Source id is required");
    }
    return c.json(await dataAccess.getStructure(sourceId));
  });

  app.post("/api/series/query", async (c) => {
    const body = await c.req.json();
    return c.json(await dataAccess.querySeries(body));
  });

  // 记录 → 编译产物的关联状态；找不到产物也是正常结果（`unlinked`）。
  app.get("/api/artifact", async (c) => {
    const lookup = await buildArtifactLookup(c);
    return c.json(
      await resolveArtifact({
        dataDir: lookup.dataDir,
        artifactRoot: lookup.artifactRoot,
        override: lookup.override,
        sourceId: lookup.sourceId,
        artifactKey: lookup.artifactKey,
        backend: lookup.backend,
        executionOrder: lookup.executionOrder,
      }),
    );
  });

  // 产物端口清单 + 每个记录列命中的端口。
  app.get("/api/artifact/ports", async (c) => {
    return c.json(await collectArtifactPorts(await buildArtifactLookup(c)));
  });

  app.get("/api/templates", async (c) => {
    const slug = c.req.query("slug");
    if (slug === undefined) {
      // 不带 slug 时返回裸数组摘要，按 `savedAt` 倒序。
      return c.json(await workspaceStore.listTemplates());
    }
    const record = await workspaceStore.loadTemplate(slug);
    if (!record) {
      throw createHttpError(404, `Template not found: ${slug}`);
    }
    return c.json(record);
  });

  app.put("/api/templates", async (c) => {
    const body = templateSaveRequestSchema.parse(await c.req.json());
    return c.json(await workspaceStore.saveTemplate(body.name, body.view));
  });

  app.delete("/api/templates", async (c) => {
    const slug = requireQuery(c, "slug");
    const { removed } = await workspaceStore.removeTemplate(slug);
    if (!removed) {
      throw createHttpError(404, `Template not found: ${slug}`);
    }
    return c.json({ status: "ok" as const });
  });

  app.get("/api/workspace", async (c) => {
    const loaded = await workspaceStore.load();
    if (!loaded.view) return c.json(loaded);
    const result = resolveView(loaded.view, await collectContext(dataAccess));
    return c.json({
      view: withArtifactRoots(
        result.view,
        await workspaceStore.loadArtifactRoots(),
      ),
      warnings: [...loaded.warnings, ...result.warnings],
    });
  });

  app.put("/api/workspace", async (c) => {
    const body = await c.req.json();
    const resolved = resolveView(body, await collectContext(dataAccess));
    // 从原始请求体取回 `artifactRoots`：`resolveView` 已经把它丢掉了。
    await workspaceStore.save(
      withArtifactRoots(resolved.view, parseArtifactRoots(body)),
    );
    return c.json({ status: "ok" as const });
  });

  app.get("/api/script/startup", (c) => c.json(startup));

  // 子进程完成即 200（含非零退出与超时），只有请求级问题才 4xx。
  app.post("/api/script/run", async (c) => {
    const body = scriptRunRequestSchema.parse(await c.req.json());
    return c.json(
      await executeScript(body.path, await collectContext(dataAccess), {
        timeoutMs: body.timeoutMs ?? scriptTimeout,
      }),
    );
  });

  app.post("/api/view/resolve", async (c) => {
    const body = await c.req.json();
    const resolved = resolveView(body, await collectContext(dataAccess));
    // 与 `/api/workspace` 一致：解析会丢掉 `artifactRoots`，这里补回以便前端回读。
    return c.json({
      ...resolved,
      view: withArtifactRoots(resolved.view, parseArtifactRoots(body)),
    });
  });

  app.post("/api/export/python", async (c) => {
    const body = exportRequestSchema.parse(await c.req.json());
    return c.json(
      await exportPython(
        body.view,
        await collectContext(dataAccess),
        body.outputDir,
        body.includeData,
      ),
    );
  });

  app.get("/api/script/types", async (c) => {
    const content = await Deno.readTextFile(
      new URL("../src/types/index.ts", import.meta.url),
    );
    c.header("Content-Disposition", 'attachment; filename="plot-api.ts"');
    return c.text(content);
  });

  app.get("/api/script/example", async (c) => {
    c.header("Content-Disposition", 'attachment; filename="comparison.ts"');
    return c.text(
      (await Deno.readTextFile(
        new URL("../examples/comparison.ts", import.meta.url),
      )).replace("../src/types/index.ts", "./plot-api.ts"),
    );
  });

  app.delete("/api/cache", async (c) => {
    const result = await clearCache();
    return c.json({ status: "ok", message: "Cache cleared", ...result });
  });

  app.get("/api/files", async (c) => {
    return c.json(await dataAccess.listFiles());
  });

  app.get("/api/structure", async (c) => {
    const filename = c.req.query("filename");
    if (!filename) {
      throw createHttpError(400, "Filename is required");
    }
    return c.json(await dataAccess.getStructure(filename));
  });

  app.post("/api/data", async (c) => {
    const body = await c.req.json();
    return c.json(await dataAccess.queryData(body));
  });

  // SSE endpoint for real-time catalog sync
  app.get("/api/events", (_c) => {
    const stream = new ReadableStream({
      start(controller) {
        clients.add(controller);
        const connectEvent = `data: ${
          JSON.stringify({ type: "connected" })
        }\n\n`;
        controller.enqueue(encoder.encode(connectEvent));
      },
      cancel(controller) {
        clients.delete(controller);
      },
    });
    return new Response(stream, {
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        Connection: "keep-alive",
      },
    });
  });

  // Static file serving
  app.use("*", async (c, next) => {
    const url = new URL(c.req.url);
    if (url.pathname.startsWith("/api/")) {
      return next();
    }

    let filePath = join(resolvedDistDir, decodeURIComponent(url.pathname));

    try {
      const fileInfo = await Deno.stat(filePath);
      if (fileInfo.isDirectory) {
        filePath = join(filePath, "index.html");
      }
      const content = await Deno.readFile(filePath);
      const ext = filePath.slice(filePath.lastIndexOf("."));
      const contentType = MIME_TYPES[ext] || "application/octet-stream";
      const headers: Record<string, string> = { "Content-Type": contentType };
      if (dev) {
        // 开发模式下前端产物可能被反复重建，禁用缓存避免浏览器沿用旧构建。
        headers["Cache-Control"] = "no-store";
      }
      return new Response(content, { headers });
    } catch {
      return next();
    }
  });

  // SPA fallback
  app.notFound(async (c) => {
    const url = new URL(c.req.url);
    if (url.pathname.startsWith("/api/")) {
      return c.json({ detail: "Not found" }, 404);
    }
    try {
      const html = await Deno.readFile(join(resolvedDistDir, "index.html"));
      return new Response(html, { headers: { "Content-Type": "text/html" } });
    } catch {
      return c.json({ detail: "Not found" }, 404);
    }
  });

  // Error handler：zod/JSON 语法错误与缺参数统一 400，其余沿用 statusCode 或 500。
  app.onError((err, c) => {
    const status = errorStatus(err);
    const body: { detail: string; stack?: string } = {
      detail: errorDetail(err) || "Internal server error",
    };
    if (dev && err instanceof Error && err.stack) {
      // 开发模式附带调用栈，便于本地定位；生产响应只保留简短错误信息。
      body.stack = err.stack;
    }
    return c.json(body, status as never);
  });

  return {
    app,
    dataDir: dataAccess.dataDir,
    broadcast,
    async close() {
      for (const controller of clients) {
        try {
          controller.close();
        } catch {
          // ignore
        }
      }
      clients.clear();
      await dataAccess.close();
    },
  };
}

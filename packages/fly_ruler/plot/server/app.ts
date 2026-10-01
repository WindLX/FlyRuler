/**
 * Hono 应用装配：注册 `fr-plot` 的 REST/SSE 路由、静态产物服务、SPA 回退与统一错误处理，
 * 并把数据目录、工作区存储与 SSE 广播句柄交给调用方。
 */
import { Hono } from "hono";
import { join } from "@std/path";
import { createDataAccess } from "./data.ts";
import { createWorkspaceStore } from "./workspace.ts";
import { clearCache } from "./cache.ts";

/**
 * 创建 `fr-plot` 应用所需的运行参数。
 */
type PlotApplicationOptions = {
  /** 挂载的数据目录，扫描其顶层 `.parquet` 与同名 `_metadata.json`。 */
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
};

/**
 * 通过 SSE 推送给前端的同步事件。
 */
type SyncEvent = {
  /** 数据目录内容变化，前端应重新拉取目录。 */
  type: "catalogChanged";
};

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
 * 创建 `fr-plot` 的 Hono 应用实例并完成数据访问与工作区存储的装配。
 *
 * 路由分三部分：`/api/*` 提供健康检查、目录/结构读取、曲线查询、工作区读写与缓存清理；
 * `/api/events` 是 SSE 长连接；其余路径走静态产物服务，未命中再由 `notFound` 回退到 SPA 入口。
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
}: PlotApplicationOptions) {
  const app = new Hono();
  const dataAccess = await createDataAccess(dataDir);
  const workspaceStore = await createWorkspaceStore(rootDir, dataDir);
  const clients = new Set<ReadableStreamDefaultController>();
  const encoder = new TextEncoder();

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

  app.get("/api/catalog/:sourceId", async (c) => {
    const sourceId = c.req.param("sourceId");
    if (!sourceId) {
      throw new Error("Source id is required");
    }
    return c.json(await dataAccess.getStructure(sourceId));
  });

  app.post("/api/series/query", async (c) => {
    const body = await c.req.json();
    return c.json(await dataAccess.querySeries(body));
  });

  app.get("/api/workspace", async (c) => {
    return c.json(await workspaceStore.load());
  });

  app.put("/api/workspace", async (c) => {
    const body = await c.req.json();
    await workspaceStore.save(body);
    return c.json({ status: "ok" as const });
  });

  app.delete("/api/cache", async (c) => {
    const result = await clearCache();
    return c.json({ status: "ok", message: "Cache cleared", ...result });
  });

  app.get("/api/files", async (c) => {
    return c.json(await dataAccess.listFiles());
  });

  app.get("/api/structure/:filename", async (c) => {
    const filename = c.req.param("filename");
    if (!filename) {
      throw new Error("Filename is required");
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

  // Error handler
  app.onError((err, c) => {
    const status = (err as Error & { statusCode?: number }).statusCode ?? 500;
    const body: { detail: string; stack?: string } = {
      detail: err.message || "Internal server error",
    };
    if (dev && err.stack) {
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

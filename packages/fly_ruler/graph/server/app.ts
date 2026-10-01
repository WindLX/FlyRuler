/**
 * 模块职责：装配 Hono 应用，注册 `/api/health` 与 `/api/system` 两个只读接口，
 * 托管前端 `dist/` 静态资源，并提供 SPA 回退与统一的 JSON 错误响应。
 */

import { Hono } from "hono";
import { join } from "@std/path";
import { createSystemAccess } from "./data.ts";

/** 创建 graph 应用所需的启动参数。 */
type GraphApplicationOptions = {
  /** 产物、清单或构建目录；构建目录会按清单 mtime 自动选择最新产物。 */
  artifactPath: string;
  /** 程序运行根目录，用于在无法从 `import.meta.dirname` 推断时定位 `dist/`。 */
  rootDir: string;
  /** 监听地址；本模块不直接使用，仅由 CLI 透传以便日志与路由共用同一份配置。 */
  host: string;
  /** 监听端口；同样仅由 CLI 透传使用。 */
  port: number;
};

/** 静态资源扩展名到 `Content-Type` 的映射；未命中时回退 `application/octet-stream`。 */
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
 * 创建 graph 的 Hono 应用：先建立只读产物访问，再注册 API、静态托管、SPA 回退与错误处理。
 *
 * @param options 见 `GraphApplicationOptions`。
 * @returns `app` 供 `Deno.serve` 使用；`artifactPath` 是实际选中的产物路径，用于启动日志；
 *   `close` 释放产物访问句柄。
 * @throws 产物无法发现、schema 版本不受支持或摘要校验失败时，由 `createSystemAccess` 抛出 `Error`。
 */
export async function createGraphApplication({
  artifactPath,
  rootDir,
}: GraphApplicationOptions) {
  const app = new Hono();
  const systemAccess = await createSystemAccess(artifactPath);

  const distDir = import.meta.dirname
    ? join(import.meta.dirname, "..", "dist")
    : join(rootDir, "dist");

  // ── API routes ──

  app.get("/api/health", (c) => {
    return c.json({
      status: "ok",
      artifact: systemAccess.artifactPath,
      system: systemAccess.systemPath,
    });
  });

  app.get("/api/system", async (c) => {
    return c.json(await systemAccess.getSystem());
  });

  // Static file serving
  app.use("*", async (c, next) => {
    const url = new URL(c.req.url);
    if (url.pathname.startsWith("/api/")) {
      return next();
    }

    let filePath = join(distDir, decodeURIComponent(url.pathname));

    try {
      const fileInfo = await Deno.stat(filePath);
      if (fileInfo.isDirectory) {
        filePath = join(filePath, "index.html");
      }
      const content = await Deno.readFile(filePath);
      const ext = filePath.slice(filePath.lastIndexOf("."));
      const contentType = MIME_TYPES[ext] || "application/octet-stream";
      return new Response(content, {
        headers: { "Content-Type": contentType },
      });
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
      const html = await Deno.readFile(join(distDir, "index.html"));
      return new Response(html, { headers: { "Content-Type": "text/html" } });
    } catch {
      return c.json({ detail: "Not found" }, 404);
    }
  });

  // Error handler
  app.onError((err, c) => {
    const status = (err as Error & { statusCode?: number }).statusCode ?? 500;
    return c.json(
      { detail: err.message || "Internal server error" },
      status as never,
    );
  });

  return {
    app,
    artifactPath: systemAccess.artifactPath,
    async close() {
      await systemAccess.close();
    },
  };
}

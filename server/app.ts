import { Hono } from "hono";
import { join } from "@std/path";
import { createSystemAccess } from "./data.ts";

type GraphApplicationOptions = {
  artifactPath: string;
  rootDir: string;
  host: string;
  port: number;
};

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

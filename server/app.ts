import { Hono } from "hono";
import { join } from "@std/path";
import { createDataAccess } from "./data.ts";
import { createWorkspaceStore } from "./workspace.ts";

type PlotApplicationOptions = {
  dataDir: string;
  rootDir: string;
  host: string;
  port: number;
  dev?: boolean;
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

export async function createPlotApplication({
  dataDir,
  rootDir,
  host: _host,
  port: _port,
  dev: _dev = false,
}: PlotApplicationOptions) {
  const app = new Hono();
  const dataAccess = await createDataAccess(dataDir);
  const workspaceStore = await createWorkspaceStore(rootDir, dataDir);

  const distDir = import.meta.dirname
    ? join(import.meta.dirname, "..", "dist")
    : join(rootDir, "dist");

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
    dataDir: dataAccess.dataDir,
    async close() {
      await dataAccess.close();
    },
  };
}

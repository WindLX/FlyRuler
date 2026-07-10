import { Hono } from "hono";
import { join } from "@std/path";
import { createDataAccess } from "./data.ts";
import { createLiveManager } from "./live.ts";
import { createWorkspaceStore } from "./workspace.ts";
import { clearCache } from "./cache.ts";

type PlotApplicationOptions = {
  dataDir: string;
  rootDir: string;
  host: string;
  port: number;
  dev?: boolean;
};

type SyncEvent = {
  type: "catalogChanged";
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
  const clients = new Set<ReadableStreamDefaultController>();
  const encoder = new TextEncoder();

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

  const liveManager = createLiveManager({
    onCatalogChanged: () => broadcast({ type: "catalogChanged" }),
  });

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
    return c.json([
      ...(await dataAccess.listFiles()),
      ...liveManager.listSources(),
    ]);
  });

  app.get("/api/catalog/:sourceId", async (c) => {
    const sourceId = c.req.param("sourceId");
    if (!sourceId) {
      throw new Error("Source id is required");
    }
    if (liveManager.hasSource(sourceId)) {
      return c.json(liveManager.getStructure(sourceId));
    }
    return c.json(await dataAccess.getStructure(sourceId));
  });

  app.post("/api/series/query", async (c) => {
    const body = await c.req.json();
    const selections = Array.isArray(body?.selections) ? body.selections : [];
    const liveSelections = selections.filter((
      selection: { sourceId?: string },
    ) =>
      selection.sourceId ? liveManager.hasSource(selection.sourceId) : false
    );
    const fileSelections = selections.filter(
      (selection: { sourceId?: string }) =>
        !selection.sourceId || !liveManager.hasSource(selection.sourceId),
    );
    const series = [];
    if (fileSelections.length > 0) {
      const response = await dataAccess.querySeries({
        ...body,
        selections: fileSelections,
      });
      series.push(...response.series);
    }
    if (liveSelections.length > 0) {
      const response = liveManager.querySeries({
        ...body,
        selections: liveSelections,
      });
      series.push(...response.series);
    }
    return c.json({ series });
  });

  app.get("/api/live/ws", (c) => {
    const { socket, response } = Deno.upgradeWebSocket(c.req.raw);
    liveManager.handleSocket(socket);
    return response;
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
      liveManager.close();
      await dataAccess.close();
    },
  };
}

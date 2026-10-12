import { Hono } from "hono";
import { ZodError } from "zod";
import { join } from "@std/path";
import {
  createHttpError,
  exportRequestSchema,
  scriptFileSaveSchema,
  scriptRunRequestSchema,
} from "./schema.ts";
import { createStudioSession } from "./session.ts";
import { resolveView } from "./view.ts";
import { exportPython } from "./export.ts";
import { DEFAULT_SCRIPT_TIMEOUT_MS, executeScript } from "./script.ts";
import { readScriptExample, readScriptTypes } from "./script_assets.ts";
import { parsePlotView } from "../src/types/view.ts";
import type { StudioWorkspace } from "../src/types/studio.ts";
import type { PlotContext } from "../src/types/index.ts";
import { createStaticHandler } from "./static.ts";

export type StudioApplicationOptions = {
  rootDir: string;
  host: string;
  port: number;
  dev?: boolean;
  distDir?: string;
  initialPaths?: string[];
  cacheDir?: string;
};
function status(error: unknown): number {
  if (error instanceof ZodError || error instanceof SyntaxError) return 400;
  if (
    typeof error === "object" && error !== null && "statusCode" in error &&
    typeof error.statusCode === "number"
  ) return error.statusCode;
  return 500;
}
function detail(error: unknown): string {
  if (error instanceof ZodError) {
    return error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join(
      "; ",
    );
  }
  return error instanceof Error ? error.message : String(error);
}

export async function createStudioApplication(
  options: StudioApplicationOptions,
) {
  const session = await createStudioSession(
    options.rootDir,
    options.cacheDir,
    options.initialPaths,
  );
  const app = new Hono();
  const clients = new Set<ReadableStreamDefaultController<Uint8Array>>();
  const encoder = new TextEncoder();
  const emit = (
    type: "catalogChanged" | "scriptChanged" | "resourcesChanged",
    sources: string[],
  ) => {
    const chunk = encoder.encode(
      `data: ${JSON.stringify({ type, sources })}\n\n`,
    );
    for (const client of clients) {
      try {
        client.enqueue(chunk);
      } catch {
        clients.delete(client);
      }
    }
  };
  session.onChange(emit);
  const requireQuery = (c: HonoContext, name: string) => {
    const v = c.req.query(name);
    if (!v) throw createHttpError(400, `Missing query parameter: ${name}`);
    return v;
  };
  app.onError((error, c) =>
    c.json({
      detail: detail(error),
      ...(options.dev
        ? { stack: error instanceof Error ? error.stack : undefined }
        : {}),
    }, status(error) as 400)
  );
  app.get("/api/health", (c) => c.json({ status: "ok" }));
  app.get("/api/resources", (c) => c.json(session.catalog()));
  app.post("/api/resources", async (c) => {
    const body = await c.req.json() as { paths?: unknown };
    if (
      !Array.isArray(body.paths) ||
      !body.paths.every((p) => typeof p === "string")
    ) throw createHttpError(400, "paths must be string[]");
    const result = await session.addRoots(body.paths);
    emit("resourcesChanged", []);
    emit("catalogChanged", []);
    return c.json(result);
  });
  app.delete("/api/resources/:rootId", async (c) => {
    const result = await session.removeRoot(c.req.param("rootId"));
    emit("resourcesChanged", []);
    emit("catalogChanged", []);
    return c.json(result);
  });
  app.patch("/api/resources/:rootId", async (c) => {
    const body = await c.req.json() as { path?: unknown };
    if (typeof body.path !== "string" || !body.path) {
      throw createHttpError(400, "path must be a non-empty string");
    }
    const result = await session.relocateRoot(c.req.param("rootId"), body.path);
    emit("resourcesChanged", []);
    emit("catalogChanged", []);
    return c.json(result);
  });
  app.get(
    "/api/browse",
    async (c) => c.json(await session.browse(c.req.query("path") ?? "")),
  );
  app.get("/api/catalog", async (c) => {
    const data = await session.data.listFiles();
    return c.json(
      await Promise.all(data.map(async (entry) => {
        const resource = session.getResource(entry.id);
        const structure = await session.data.getStructure(entry.id);
        return {
          ...entry,
          name: resource.relativePath,
          rootId: resource.rootId,
          relativePath: resource.relativePath,
          path: resource.path,
          columns: structure.columns.length,
          time_range: structure.time_range,
        };
      })),
    );
  });
  app.get(
    "/api/catalog/structure",
    async (c) =>
      c.json(await session.data.getStructure(requireQuery(c, "sourceId"))),
  );
  app.post(
    "/api/series/query",
    async (c) => c.json(await session.data.querySeries(await c.req.json())),
  );
  app.get(
    "/api/models/:resourceId",
    async (c) => c.json(await session.modelSnapshot(c.req.param("resourceId"))),
  );
  app.get("/api/artifact", async (c) => {
    const resolution = await session.resolveSourceArtifact(
      requireQuery(c, "sourceId"),
    );
    const { ports: _ports, columns: _columns, ...response } = resolution;
    return c.json(response);
  });
  app.get("/api/artifact/ports", async (c) => {
    const resolution = await session.resolveSourceArtifact(
      requireQuery(c, "sourceId"),
    );
    return c.json({ ports: resolution.ports, columns: resolution.columns });
  });
  app.get("/api/script/files", (c) => {
    return c.json(session.listScripts(requireQuery(c, "scriptId")));
  });
  app.get(
    "/api/script/file",
    async (c) => c.json(await session.readScript(requireQuery(c, "id"))),
  );
  app.put("/api/script/file", async (c) => {
    const parsed = scriptFileSaveSchema.parse(await c.req.json());
    const result = await session.saveScript(
      parsed.id,
      parsed.content,
      parsed.revision,
    );
    emit("scriptChanged", [parsed.id]);
    return c.json(result);
  });
  app.post("/api/script/run", async (c) => {
    const parsed = scriptRunRequestSchema.parse(await c.req.json());
    const path = session.scriptPath(parsed.scriptId);
    const context: PlotContext = await session.collectContext();
    return c.json(
      await executeScript(path, context, {
        timeoutMs: parsed.timeoutMs ?? DEFAULT_SCRIPT_TIMEOUT_MS,
      }),
    );
  });
  app.get(
    "/api/script/types",
    async (c) =>
      c.text(await readScriptTypes(), 200, {
        "content-type": "text/plain; charset=utf-8",
      }),
  );
  app.get(
    "/api/script/example",
    async (c) =>
      c.text(await readScriptExample(), 200, {
        "content-type": "text/plain; charset=utf-8",
      }),
  );
  app.post(
    "/api/view/resolve",
    async (c) =>
      c.json(resolveView(await c.req.json(), await session.collectContext())),
  );
  app.post("/api/export/python", async (c) => {
    const body = exportRequestSchema.parse(await c.req.json());
    return c.json(
      await exportPython(
        body.view,
        await session.collectContext(),
        body.outputDir,
        body.includeData,
      ),
    );
  });
  app.get(
    "/api/workspace",
    (c) =>
      c.json({
        workspace: session.getWorkspace(),
        warnings: session.getWorkspaceWarnings(),
      }),
  );
  app.put("/api/workspace", async (c) => {
    const workspace = await c.req.json() as StudioWorkspace;
    await session.saveWorkspace(workspace);
    return c.json({ status: "ok" });
  });
  app.post("/api/workspace/save-file", async (c) => {
    const body = await c.req.json() as {
      path: string;
      workspace: StudioWorkspace;
    };
    if (typeof body.path !== "string") {
      throw createHttpError(400, "path is required");
    }
    return c.json(await session.workspaceFile(body.path, body.workspace));
  });
  app.post("/api/workspace/load-file", async (c) => {
    const body = await c.req.json() as { path: string };
    if (typeof body.path !== "string") {
      throw createHttpError(400, "path is required");
    }
    const result = await session.workspaceFile(body.path);
    if ("workspace" in result && result.workspace) {
      await session.saveWorkspace(result.workspace);
    }
    return c.json(result);
  });
  app.post("/api/workspace/import-plot", async (c) => {
    const body = await c.req.json() as { view: unknown; rootId: string };
    const root = session.rootFor(body.rootId);
    const view = parsePlotView(body.view);
    const migration = new Map<string, string>();
    view.runs = view.runs.map((run) => {
      const old = run.sourceId;
      const candidates = [...session.resources.values()].filter((r) =>
        r.rootId === root.id && r.kind === "data" &&
        (r.relativePath === old || r.name === old)
      );
      if (candidates.length !== 1) {
        throw createHttpError(
          422,
          `Cannot uniquely migrate old source id: ${old}`,
        );
      }
      migration.set(old, candidates[0]!.id);
      return { ...run, sourceId: candidates[0]!.id };
    });
    for (const chart of view.charts) {
      chart.curveStyles = chart.curveStyles.map((s) => {
        const [old, batch, column] = JSON.parse(s.curveKey) as [
          string,
          number,
          string,
        ];
        const source = migration.get(old);
        if (!source) {
          throw createHttpError(422, `Cannot migrate curve source: ${old}`);
        }
        return { ...s, curveKey: JSON.stringify([source, batch, column]) };
      });
    }
    return c.json(resolveView(view, await session.collectContext()));
  });
  app.get("/api/events", (_c) => {
    let attached: ReadableStreamDefaultController<Uint8Array> | undefined;
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        attached = controller;
        clients.add(controller);
        controller.enqueue(encoder.encode(": connected\n\n"));
      },
      cancel() {
        if (attached) clients.delete(attached);
      },
    });
    return new Response(stream, {
      headers: {
        "content-type": "text/event-stream",
        "cache-control": "no-cache",
        "connection": "keep-alive",
      },
    });
  });
  app.get(
    "/*",
    createStaticHandler(
      options.distDir ?? join(options.rootDir, "dist"),
      options.dev ?? false,
    ),
  );
  return {
    app,
    close: async () => {
      for (const client of clients) client.close();
      clients.clear();
      await session.close();
    },
  };
}
type HonoContext = import("hono").Context;

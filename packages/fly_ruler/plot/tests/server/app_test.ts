import { assertEquals, assertExists, assertStringIncludes } from "@std/assert";
import { createPlotApplication } from "../../server/app.ts";
import { clearCache, getCacheDir } from "../../server/cache.ts";
import { join } from "@std/path";
import { sampleView } from "./fixtures.ts";

Deno.test("DELETE /api/cache returns success with path and removed count", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  // Pre-populate cache with a file so we can verify it clears
  const cacheDir = getCacheDir();
  await Deno.mkdir(join(cacheDir, "workspaces"), { recursive: true });
  await Deno.writeTextFile(join(cacheDir, "workspaces", "test.json"), "{}");

  const req = new Request("http://localhost/api/cache", { method: "DELETE" });
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body.status, "ok");
  assertStringIncludes(body.message, "Cache cleared");
  assertEquals(body.path, cacheDir);
  assertExists(body.removed);
  assertEquals(typeof body.removed, "number");

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("DELETE /api/cache works on empty cache", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  // Clear cache first so it's empty
  await clearCache();

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/cache", { method: "DELETE" });
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body.status, "ok");
  assertEquals(body.removed, 0);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("GET /api/health returns ok with data_dir", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const {
    app,
    dataDir: _appDataDir,
    close,
  } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/health");
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = await res.json();
  assertEquals(body.status, "ok");
  assertStringIncludes(body.data_dir, "data");

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

// ── Upstream-compat tests (new compiled_model metadata, effect category) ──

const TEST_DATA_DIR = join(import.meta.dirname!, "test-data");

Deno.test("GET /api/catalog returns metadata with compiled_model fields", async () => {
  const { app, close } = await createPlotApplication({
    dataDir: TEST_DATA_DIR,
    rootDir: TEST_DATA_DIR,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/catalog");
  const res = await app.fetch(req);

  assertEquals(res.status, 200);
  const body = (await res.json()) as Array<Record<string, unknown>>;
  assertExists(body.length > 0);
  const entry = body[0]!;
  assertExists(entry.metadata);
  const meta = entry.metadata as Record<string, unknown>;

  // Top-level backend / dt should be lifted from compiled_model
  assertEquals(meta.backend, "NumPyBackend");
  assertEquals(meta.dt, 0.01);

  // New fields lifted from compiled_model
  assertEquals(meta.n_x, 2);
  assertEquals(meta.n_u, 1);
  assertEquals(meta.n_y, 2);
  assertExists(Array.isArray(meta.execution_order));
  assertEquals((meta.execution_order as string[])[0], "Root.ss");

  await close();
});

Deno.test("GET /api/catalog/:id structure includes effect category in variable tree", async () => {
  const { app, close } = await createPlotApplication({
    dataDir: TEST_DATA_DIR,
    rootDir: TEST_DATA_DIR,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request(
    "http://localhost/api/catalog/structure?sourceId=test_data.parquet",
  );
  const res = await app.fetch(req);
  assertEquals(res.status, 200);
  const body = (await res.json()) as { variables: Record<string, unknown> };

  // Should have effect category
  assertExists(body.variables.effect);
  const effectGroup = body.variables.effect as Record<string, unknown>;
  assertExists(effectGroup["Root.ss::energy"]);

  // Should have p (parameters) category with array entries
  assertExists(body.variables.p);
  const paramGroup = body.variables.p as Record<string, unknown>;
  assertExists(paramGroup["Root.ss::A"]);
  assertExists(Array.isArray(paramGroup["Root.ss::A"]));
  assertEquals((paramGroup["Root.ss::A"] as Array<unknown>).length, 2);

  await close();
});

Deno.test("POST /api/series/query returns data for effect and parameter columns", async () => {
  const { app, close } = await createPlotApplication({
    dataDir: TEST_DATA_DIR,
    rootDir: TEST_DATA_DIR,
    host: "127.0.0.1",
    port: 0,
  });

  const req = new Request("http://localhost/api/series/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      selections: [
        {
          sourceId: "test_data.parquet",
          batch: 0,
          column: "effect:Root.ss::energy",
        },
        { sourceId: "test_data.parquet", batch: 0, column: "p:Root.ss::A[0]" },
      ],
    }),
  });
  const res = await app.fetch(req);
  assertEquals(res.status, 200);
  const body = (await res.json()) as { series: Array<Record<string, unknown>> };
  assertEquals(body.series.length, 2);

  const effectSeries = body.series.find((s) =>
    s.column === "effect:Root.ss::energy"
  );
  assertExists(effectSeries);
  assertExists((effectSeries!.points as Array<unknown>).length > 0);

  const paramSeries = body.series.find((s) => s.column === "p:Root.ss::A[0]");
  assertExists(paramSeries);
  assertExists((paramSeries!.points as Array<unknown>).length > 0);

  await close();
});

// ── dev mode semantics: static assets are not cached, errors carry stacks ──

async function createAppWithDist(
  distDir: string,
  dataDir: string,
  dev: boolean,
) {
  await Deno.mkdir(distDir, { recursive: true });
  await Deno.writeTextFile(join(distDir, "index.html"), "<!doctype html>");
  return await createPlotApplication({
    dataDir,
    rootDir: distDir,
    host: "127.0.0.1",
    port: 0,
    dev,
    distDir,
  });
}

Deno.test("dev mode serves static assets with no-store cache control", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  const distDir = join(tmpDir, "dist");
  await Deno.mkdir(dataDir);

  const { app, close } = await createAppWithDist(distDir, dataDir, true);

  const res = await app.fetch(new Request("http://localhost/index.html"));
  assertEquals(res.status, 200);
  assertEquals(res.headers.get("cache-control"), "no-store");

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("production mode does not force no-store on static assets", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  const distDir = join(tmpDir, "dist");
  await Deno.mkdir(dataDir);

  const { app, close } = await createAppWithDist(distDir, dataDir, false);

  const res = await app.fetch(new Request("http://localhost/index.html"));
  assertEquals(res.status, 200);
  assertEquals(res.headers.get("cache-control"), null);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("dev mode includes a stack in API error responses", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
    dev: true,
  });

  const res = await app.fetch(
    new Request(
      "http://localhost/api/catalog/structure?sourceId=definitely-missing.parquet",
    ),
  );
  assertEquals(res.status, 404);
  const body = (await res.json()) as { detail: string; stack?: string };
  assertStringIncludes(body.detail, "not found");
  assertExists(body.stack);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("production mode omits the stack from API error responses", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const res = await app.fetch(
    new Request(
      "http://localhost/api/catalog/structure?sourceId=definitely-missing.parquet",
    ),
  );
  assertEquals(res.status, 404);
  const body = (await res.json()) as { detail: string; stack?: string };
  assertEquals(body.stack, undefined);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("missing query parameters and invalid bodies are 400", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  // 缺 `sourceId`：以前是 500，现在属于客户端问题。
  for (
    const path of [
      "/api/catalog/structure",
      "/api/artifact",
      "/api/artifact/ports",
    ]
  ) {
    const res = await app.fetch(new Request(`http://localhost${path}`));
    assertEquals(res.status, 400, path);
    const body = (await res.json()) as { detail: string };
    assertStringIncludes(body.detail, "required");
  }

  // 缺 `filename` 同样是 400。
  const structure = await app.fetch(
    new Request("http://localhost/api/structure"),
  );
  assertEquals(structure.status, 400);

  // zod 校验失败（script/run 缺 `path`）走 400。
  const script = await app.fetch(
    new Request("http://localhost/api/script/run", {
      method: "POST",
      body: JSON.stringify({}),
    }),
  );
  assertEquals(script.status, 400);

  // 请求体不是合法 JSON 也归入 400。
  const malformed = await app.fetch(
    new Request("http://localhost/api/series/query", {
      method: "POST",
      body: "{",
    }),
  );
  assertEquals(malformed.status, 400);

  // 模板名缺失同样被 schema 拦下。
  const template = await app.fetch(
    new Request("http://localhost/api/templates", {
      method: "PUT",
      body: JSON.stringify({ view: {} }),
    }),
  );
  assertEquals(template.status, 400);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("GET /api/artifact reports unlinked when no artifact root exists", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);
  await Deno.copyFile(
    new URL("./test-data/test_data.parquet", import.meta.url),
    join(dataDir, "test_data.parquet"),
  );
  await Deno.copyFile(
    new URL("./test-data/test_data_metadata.json", import.meta.url),
    join(dataDir, "test_data_metadata.json"),
  );

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const artifact = await app.fetch(
    new Request("http://localhost/api/artifact?sourceId=test_data.parquet"),
  );
  assertEquals(artifact.status, 200);
  const resolution = (await artifact.json()) as {
    status: string;
    warnings: string[];
  };
  assertEquals(resolution.status, "unlinked");
  assertEquals(Array.isArray(resolution.warnings), true);

  // 未知数据源是 404，而不是空结果。
  const missing = await app.fetch(
    new Request("http://localhost/api/artifact?sourceId=missing.parquet"),
  );
  assertEquals(missing.status, 404);

  const ports = await app.fetch(
    new Request(
      "http://localhost/api/artifact/ports?sourceId=test_data.parquet",
    ),
  );
  assertEquals(ports.status, 200);
  const portBody = (await ports.json()) as {
    ports: unknown[];
    columns: Record<string, unknown>;
  };
  assertEquals(Array.isArray(portBody.ports), true);
  assertEquals(typeof portBody.columns, "object");

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("templates round-trip through list, get, save and delete", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const empty = await app.fetch(new Request("http://localhost/api/templates"));
  assertEquals(empty.status, 200);
  assertEquals(await empty.json(), []);

  const saved = await app.fetch(
    new Request("http://localhost/api/templates", {
      method: "PUT",
      body: JSON.stringify({ name: "位置对比", view: sampleView() }),
    }),
  );
  assertEquals(saved.status, 200);
  const summary = (await saved.json()) as {
    slug: string;
    name: string;
    savedAt: string;
    chartCount: number;
  };
  // CJK 保留在 slug 里，空格换成 `-`。
  assertEquals(summary.name, "位置对比");
  assertEquals(summary.slug, "位置对比");
  assertEquals(summary.chartCount, 1);
  assertEquals(typeof summary.savedAt, "string");

  const listed = await app.fetch(new Request("http://localhost/api/templates"));
  const list = (await listed.json()) as Array<{ slug: string }>;
  assertEquals(list.length, 1);
  assertEquals(list[0].slug, summary.slug);

  const single = await app.fetch(
    new Request(
      `http://localhost/api/templates?slug=${encodeURIComponent(summary.slug)}`,
    ),
  );
  assertEquals(single.status, 200);
  const record = (await single.json()) as {
    slug: string;
    view: { charts: unknown[] };
  };
  assertEquals(record.slug, summary.slug);
  assertEquals(record.view.charts.length, 1);

  const missing = await app.fetch(
    new Request("http://localhost/api/templates?slug=nope"),
  );
  assertEquals(missing.status, 404);

  const removed = await app.fetch(
    new Request(
      `http://localhost/api/templates?slug=${encodeURIComponent(summary.slug)}`,
      { method: "DELETE" },
    ),
  );
  assertEquals(removed.status, 200);
  assertEquals(await removed.json(), { status: "ok" });

  const removedAgain = await app.fetch(
    new Request(
      `http://localhost/api/templates?slug=${encodeURIComponent(summary.slug)}`,
      { method: "DELETE" },
    ),
  );
  assertEquals(removedAgain.status, 404);

  // 缺 `slug` 时删除请求按 400 处理，而不是静默成功。
  const noSlug = await app.fetch(
    new Request("http://localhost/api/templates", { method: "DELETE" }),
  );
  assertEquals(noSlug.status, 400);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("GET /api/catalog lifts artifact_key but only real dump keys", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir, { recursive: true });
  await Deno.copyFile(
    new URL("./test-data/test_data.parquet", import.meta.url),
    join(dataDir, "test_data.parquet"),
  );

  // 复制元数据后补上 `artifact_key`（真实 `model.dump()` 键），并伪造一个非 dump 键。
  const metadata = JSON.parse(
    await Deno.readTextFile(
      new URL("./test-data/test_data_metadata.json", import.meta.url),
    ),
  ) as Record<string, unknown>;
  const compiled = metadata.compiled_model as Record<string, unknown>;
  compiled.artifact_key = "deadbeef";
  compiled.not_a_dump_key = "should-not-leak";
  await Deno.writeTextFile(
    join(dataDir, "test_data_metadata.json"),
    JSON.stringify(metadata),
  );

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const res = await app.fetch(new Request("http://localhost/api/catalog"));
  assertEquals(res.status, 200);
  const body = (await res.json()) as Array<Record<string, unknown>>;
  const meta = body[0]!.metadata as Record<string, unknown>;

  assertEquals(meta.artifact_key, "deadbeef");
  assertEquals(meta.backend, "NumPyBackend");
  assertEquals(meta.execution_order, ["Root.ss"]);
  // 白名单只认 `model.dump()` 且前端已声明的键，未知键不得提升。
  assertEquals(meta.not_a_dump_key, undefined);
  // `n_e` 是真实 dump 键但前端 `FileMetadata` 未声明，故同样不提升。
  assertEquals(meta.n_e, undefined);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("POST /api/script/run is 200 for a timed-out script and 404 when missing", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir);

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  // 默认导出里永不 resolve：被超时 kill 也必须以 200 + timeout:true 返回。
  // 注意两点：不能写成顶层 `await new Promise(() => {})`（Deno 会报
  // "Top-level await promise never resolved" 并以退出码 1 直接结束），
  // 也必须留一个 interval 让事件循环保持活跃，否则同样触发该检测。
  const scriptPath = join(tmpDir, "never.ts");
  await Deno.writeTextFile(
    scriptPath,
    "export default async () => {\n" +
      "  const keepAlive = setInterval(() => {}, 1000);\n" +
      "  await new Promise(() => {});\n" +
      "  clearInterval(keepAlive);\n" +
      "  return {};\n" +
      "};\n",
  );
  const timedOut = await app.fetch(
    new Request("http://localhost/api/script/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: scriptPath, timeoutMs: 1000 }),
    }),
  );
  assertEquals(timedOut.status, 200);
  const outcome = (await timedOut.json()) as {
    timeout?: boolean;
    result?: unknown;
    durationMs?: number;
  };
  assertEquals(outcome.timeout, true);
  assertEquals(outcome.result, undefined);
  assertEquals(typeof outcome.durationMs, "number");

  // 找不到脚本属于请求级问题，走 404。
  const missing = await app.fetch(
    new Request("http://localhost/api/script/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path: join(tmpDir, "missing.ts") }),
    }),
  );
  assertEquals(missing.status, 404);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("artifactRoots survive the workspace round trip and drive artifact lookup", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  await Deno.mkdir(dataDir, { recursive: true });
  await Deno.copyFile(
    new URL("./test-data/test_data.parquet", import.meta.url),
    join(dataDir, "test_data.parquet"),
  );
  await Deno.copyFile(
    new URL("./test-data/test_data_metadata.json", import.meta.url),
    join(dataDir, "test_data_metadata.json"),
  );

  const customRoot = join(tmpDir, "custom-artifacts");
  const overrideRoot = join(tmpDir, "other-artifacts");
  await Deno.mkdir(customRoot, { recursive: true });
  await Deno.mkdir(overrideRoot, { recursive: true });

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  const put = await app.fetch(
    new Request("http://localhost/api/workspace", {
      method: "PUT",
      body: JSON.stringify({
        ...sampleView(),
        artifactRoots: { "test_data.parquet": customRoot },
      }),
    }),
  );
  assertEquals(put.status, 200);

  // `resolveView` 会经 `parsePlotView` 丢掉未知字段，这里回归 `artifactRoots` 必须留存。
  const get = await app.fetch(new Request("http://localhost/api/workspace"));
  const loaded = (await get.json()) as {
    view: { artifactRoots?: Record<string, string> };
  };
  assertEquals(loaded.view.artifactRoots?.["test_data.parquet"], customRoot);

  // 未显式传 `root` 时，产物解析要回落到落盘的每源覆盖目录。
  const artifact = await app.fetch(
    new Request("http://localhost/api/artifact?sourceId=test_data.parquet"),
  );
  const resolution = (await artifact.json()) as {
    status: string;
    root?: string;
  };
  assertEquals(resolution.status, "unlinked");
  assertEquals(resolution.root, customRoot);

  // 显式 `root` 查询参数优先于落盘覆盖。
  const overridden = await app.fetch(
    new Request(
      `http://localhost/api/artifact?sourceId=test_data.parquet&root=${
        encodeURIComponent(overrideRoot)
      }`,
    ),
  );
  assertEquals(
    ((await overridden.json()) as { root?: string }).root,
    overrideRoot,
  );

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

Deno.test("GET /api/artifact finds the artifacts directory beside a nested source", async () => {
  const tmpDir = await Deno.makeTempDir({ prefix: "fly-ruler-app-test-" });
  const dataDir = join(tmpDir, "data");
  const recordingDir = join(dataDir, "plant", "numpy", "recording");
  const siblingArtifacts = join(dataDir, "plant", "numpy", "artifacts");
  await Deno.mkdir(recordingDir, { recursive: true });
  await Deno.mkdir(siblingArtifacts, { recursive: true });
  await Deno.copyFile(
    new URL("./test-data/test_data.parquet", import.meta.url),
    join(recordingDir, "nested.parquet"),
  );
  await Deno.copyFile(
    new URL("./test-data/test_data_metadata.json", import.meta.url),
    join(recordingDir, "nested_metadata.json"),
  );

  const { app, close } = await createPlotApplication({
    dataDir,
    rootDir: tmpDir,
    host: "127.0.0.1",
    port: 0,
  });

  // 数据目录下没有顶层 artifacts，只有与 recording 并列的 artifacts 目录。
  const artifact = await app.fetch(
    new Request(
      "http://localhost/api/artifact?sourceId=plant/numpy/recording/nested.parquet",
    ),
  );
  assertEquals(artifact.status, 200);
  const resolution = (await artifact.json()) as {
    status: string;
    root?: string;
  };
  assertEquals(resolution.status, "unlinked");
  assertEquals(resolution.root, siblingArtifacts);

  // 端口路由走同一套产物根推导，解析不到产物时返回空端口而不是报错。
  const ports = await app.fetch(
    new Request(
      "http://localhost/api/artifact/ports?sourceId=plant/numpy/recording/nested.parquet",
    ),
  );
  assertEquals(ports.status, 200);

  await close();
  await Deno.remove(tmpDir, { recursive: true });
});

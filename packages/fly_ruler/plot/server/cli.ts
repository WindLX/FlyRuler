#!/usr/bin/env -S deno run --allow-read --allow-net --allow-write --allow-env --allow-ffi --allow-run=deno

/**
 * `fr-plot` 命令行入口：`fr-plot serve` 启动本地查看服务（含数据目录监听与优雅退出），
 * `fr-plot cache clear` 清理缓存目录。
 */
import { Command } from "@cliffy/command";
import { gray, green, red, yellow } from "@std/fmt/colors";
import { resolve } from "@std/path";
import { createPlotApplication } from "./app.ts";
import { watchCatalog } from "./watch.ts";
import { clearCache, getCacheDir } from "./cache.ts";
import { initializeScriptWorkspace } from "./script_assets.ts";
import { DEFAULT_SCRIPT_TIMEOUT_MS } from "./script.ts";
import pkg from "../version.json" with { type: "json" };

const { version } = pkg;

/**
 * 解析生效的数据目录。
 *
 * @param explicitDataDir `--data-dir` 传入的路径，优先级最高。
 * @returns 绝对路径，优先级为 `--data-dir` > `DATA_DIR` 环境变量 > 当前目录下的 `results`。
 */
function resolveDataDir(explicitDataDir?: string): string {
  const candidate = explicitDataDir || Deno.env.get("DATA_DIR") || "results";
  return resolve(Deno.cwd(), candidate);
}

/**
 * 判断路径是否为已存在的目录。
 *
 * @param path 待检查的绝对路径。
 * @returns 路径存在且是目录时为 `true`，不存在或不是目录时为 `false`。
 * @throws 仅当读取失败的原因不是「不存在」时向上抛出。
 */
async function isDirectory(path: string): Promise<boolean> {
  try {
    return (await Deno.stat(path)).isDirectory;
  } catch (error) {
    if (error instanceof Deno.errors.NotFound) return false;
    throw error;
  }
}

/**
 * 启动 `fr-plot` 服务：装配应用、监听数据目录的 `.parquet` 变化并通过 SSE 广播，
 * 在 `SIGINT`/`SIGTERM` 时关闭 watcher、HTTP 服务与 DuckDB 连接。
 *
 * @param options `serve` 子命令解析出的参数，`dataDir` 省略时回退到 `DATA_DIR` 或 `results`。
 */
async function runServer(
  options: {
    dataDir?: string;
    host: string;
    port: number;
    dev: boolean;
    script?: string;
    artifact?: string;
    scriptTimeout?: number;
  },
) {
  const dataDir = resolveDataDir(options.dataDir);
  const { host, port, dev } = options;

  if (!(await isDirectory(dataDir))) {
    console.log(`${yellow("⚠")} Data directory not found: ${dataDir}`);
    console.log(
      `  ${
        gray("Hint:")
      } pass --data-dir <path> or set DATA_DIR; the server keeps running and starts watching once it appears.`,
    );
  }

  const rootDir = resolve(import.meta.dirname!, "..");

  const { app, close, broadcast } = await createPlotApplication({
    dataDir,
    rootDir,
    host,
    port,
    dev,
    script: options.script,
    artifact: options.artifact,
    scriptTimeout: options.scriptTimeout,
  });

  const watcher = watchCatalog(dataDir, broadcast);

  const controller = new AbortController();

  const server = Deno.serve(
    {
      hostname: host,
      port,
      signal: controller.signal,
      onListen({ hostname, port }) {
        const mode = dev ? "development" : "production";
        console.log(`\n${green("✓")} FlyRuler Plot ${mode} server running`);
        console.log(`  ${gray("URL:")}    http://${hostname}:${port}`);
        console.log(`  ${gray("Data:")}    ${dataDir}`);
        console.log(`  ${gray("Cache:")}   ${getCacheDir()}\n`);
      },
    },
    app.fetch,
  );

  let shuttingDown = false;

  const shutdown = async (signal: string) => {
    if (shuttingDown) return;
    shuttingDown = true;

    console.log(`\n${yellow("⚠")} Received ${signal}, shutting down...`);

    const forceExit = setTimeout(() => {
      console.log(`${red("✗")} Forced shutdown after timeout.`);
      Deno.exit(1);
    }, 5000);

    try {
      controller.abort();
      await server.finished;
      await watcher.close();
      await close();
      clearTimeout(forceExit);
      console.log(`${green("✓")} Shutdown complete.`);
      Deno.exit(0);
    } catch {
      clearTimeout(forceExit);
      Deno.exit(1);
    }
  };

  Deno.addSignalListener("SIGINT", () => shutdown("SIGINT"));
  Deno.addSignalListener("SIGTERM", () => shutdown("SIGTERM"));
}

const serveCommand = new Command()
  .description("Start the FlyRuler Plot server")
  .option("--data-dir <path:string>", "Path to the data directory")
  .option(
    "--script <path:string>",
    "Local TS view script (requires external Deno)",
  )
  .option(
    "--artifact <path:string>",
    "Artifact root directory used to link recordings to compiled models",
  )
  .option(
    "--script-timeout <ms:number>",
    "Timeout for a single script run in milliseconds",
    { default: DEFAULT_SCRIPT_TIMEOUT_MS },
  )
  .option("--host <host:string>", "Host to bind the server to", {
    default: "127.0.0.1",
  })
  .option("--port <port:number>", "Port to listen on", {
    default: 18000,
  })
  .option(
    "--dev",
    "Run in development mode (no-store for static assets, error stacks)",
    {
      default: false,
    },
  )
  .action((options) => runServer(options));

const cacheCommand = new Command()
  .description("Manage cache")
  .command("clear", "Clear all cached data")
  .action(async () => {
    const result = await clearCache();
    console.log(
      `${green("✓")} Cache cleared: ${result.path} (${result.removed} items)`,
    );
  });

const scriptCommand = new Command()
  .description("Create a local script workspace without starting a server")
  .command("init")
  .description(
    "Write embedded plot-api.ts, comparison.ts and deno.json; preserve existing files",
  )
  .arguments("<directory:string>")
  .action(async (_options, directory) => {
    const destination = await initializeScriptWorkspace(directory);
    console.log(
      `${
        green("✓")
      } Script workspace initialized with fr-plot ${version}: ${destination}`,
    );
    console.log("  Files: plot-api.ts, comparison.ts, deno.json");
    console.log("  Check: cd <directory> && deno task check");
    console.log(
      "  Run: fr-plot serve --data-dir <results> --script <directory>/comparison.ts",
    );
  });

new Command()
  .name("fr-plot")
  .version(version)
  .description(
    "Local simulation result viewer for FlyRuler — browse and plot Parquet data.",
  )
  .default("serve")
  .command("serve", serveCommand)
  .command("cache", cacheCommand)
  .command("script", scriptCommand)
  .parse(Deno.args);

#!/usr/bin/env -S deno run --allow-read --allow-net --allow-write

import { Command } from "@cliffy/command";
import { gray, green, red, yellow } from "@std/fmt/colors";
import { resolve } from "@std/path";
import { createGraphApplication } from "./app.ts";
import { clearCache, getCacheDir } from "./cache.ts";
import pkg from "../version.json" with { type: "json" };

const { version } = pkg;

function resolveDataDir(explicitDataDir?: string): string {
  const candidate = explicitDataDir || Deno.env.get("DATA_DIR") || "systems";
  return resolve(Deno.cwd(), candidate);
}

async function runServer(options: {
  dataDir?: string;
  host: string;
  port: number;
  dev: boolean;
}) {
  const dataDir = resolveDataDir(options.dataDir);
  const { host, port, dev } = options;

  const rootDir = resolve(import.meta.dirname!, "..");

  const { app, close, broadcast } = await createGraphApplication({
    dataDir,
    rootDir,
    host,
    port,
    dev,
  });

  // Watch data directory for JSON file changes and broadcast updates
  let broadcastTimer: ReturnType<typeof setTimeout> | null = null;
  const DEBOUNCE_MS = 300;

  function scheduleBroadcast() {
    if (broadcastTimer !== null) {
      clearTimeout(broadcastTimer);
    }
    broadcastTimer = setTimeout(() => {
      broadcastTimer = null;
      broadcast({ type: "systemChanged" });
    }, DEBOUNCE_MS);
  }

  // Ensure data directory exists before watching
  let watcher: Deno.FsWatcher | null = null;
  try {
    await Deno.mkdir(dataDir, { recursive: true });
  } catch {
    // ignore if already exists
  }

  try {
    watcher = Deno.watchFs(dataDir, { recursive: false });
  } catch (err) {
    console.warn(`${yellow("⚠")} Failed to watch data directory: ${err}`);
  }

  const watchTask = watcher
    ? (async () => {
        for await (const event of watcher!) {
          const hasJson = event.paths.some((p) =>
            p.toLowerCase().endsWith(".json"),
          );
          if (hasJson) {
            scheduleBroadcast();
          }
        }
      })()
    : Promise.resolve();

  const controller = new AbortController();

  const server = Deno.serve(
    {
      hostname: host,
      port,
      signal: controller.signal,
      onListen({ hostname, port }) {
        const mode = dev ? "development" : "production";
        console.log(`\n${green("✓")} FlyRuler Graph ${mode} server running`);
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
      watcher?.close();
      await watchTask.catch(() => {});
      if (broadcastTimer !== null) {
        clearTimeout(broadcastTimer);
        broadcastTimer = null;
      }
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
  .description("Start the FlyRuler Graph server")
  .option("--data-dir <path:string>", "Path to the data directory containing system JSON files")
  .option("--host <host:string>", "Host to bind the server to", {
    default: "127.0.0.1",
  })
  .option("--port <port:number>", "Port to listen on", {
    default: 18001,
  })
  .option("--dev", "Run in development mode", { default: false })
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

new Command()
  .name("fr-graph")
  .version(version)
  .description(
    "Visual system graph editor for FlyRuler — browse and inspect model topology.",
  )
  .default("serve")
  .command("serve", serveCommand)
  .command("cache", cacheCommand)
  .parse(Deno.args);

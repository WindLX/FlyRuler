#!/usr/bin/env -S deno run --allow-read --allow-net --allow-write --allow-env --allow-ffi --allow-run=deno
/** Studio 与两个历史命令共用的进程入口；裸启动不发现工作目录。 */
import { Command } from "@cliffy/command";
import { resolve } from "@std/path";
import { createStudioApplication } from "./app.ts";
import { initializeScriptWorkspace } from "./script_assets.ts";
import pkg from "../version.json" with { type: "json" };

interface ServeOptions {
  host: string;
  port: number;
  dev: boolean;
  dataDir?: string;
  artifact?: string;
  script?: string;
  open?: string[];
}

async function serve(options: ServeOptions) {
  const initialPaths = [
    ...(options.open ?? []),
    ...[options.dataDir, options.artifact, options.script].filter(
      (path): path is string => path !== undefined,
    ),
  ];
  const application = await createStudioApplication({
    rootDir: resolve(import.meta.dirname!, ".."),
    host: options.host,
    port: options.port,
    dev: options.dev,
    initialPaths,
  });
  const server = Deno.serve({
    hostname: options.host,
    port: options.port,
    onListen({ hostname, port }) {
      console.log(`FlyRuler Studio ${pkg.version}`);
      console.log(`http://${hostname}:${port}`);
      console.log(
        "Add files or directories in the workspace resource library.",
      );
    },
  }, application.app.fetch);
  let closing = false;
  async function shutdown() {
    if (closing) return;
    closing = true;
    await application.close();
    await server.shutdown();
  }
  const signals: Deno.Signal[] = Deno.build.os === "windows"
    ? ["SIGINT"]
    : ["SIGINT", "SIGTERM"];
  for (const signal of signals) Deno.addSignalListener(signal, shutdown);
  try {
    await server.finished;
  } finally {
    for (const signal of signals) Deno.removeSignalListener(signal, shutdown);
    if (!closing) await application.close();
  }
}

const scriptCommand = new Command()
  .description("Create typed plotting scripts")
  .command("init", "Initialize a script directory without overwriting files")
  .arguments("<directory:string>")
  .action(async (_options, directory) => {
    const path = await initializeScriptWorkspace(directory);
    console.log(
      `Script workspace initialized with fr-studio ${pkg.version}: ${path}`,
    );
    console.log(
      "Add this directory and recording files in the Studio resource library.",
    );
  });

const command = new Command()
  .name("fr-studio")
  .version(pkg.version)
  .description("FlyRuler simulation and model workspace")
  .globalOption("--host <host:string>", "Local server address", {
    default: "127.0.0.1",
  })
  .globalOption("--port <port:number>", "Local server port", { default: 18000 })
  .globalOption("--dev", "Development static assets", { default: false })
  .globalOption("--open <path:string>", "Add an explicit resource", {
    collect: true,
  })
  .globalOption("--data-dir <path:string>", "Add a recording directory")
  .globalOption("--artifact <path:string>", "Add compiled model resources")
  .globalOption("--script <path:string>", "Add a script without running it")
  .action(serve)
  .command("serve", "Start the workspace")
  .action(serve)
  .reset()
  .command("script", scriptCommand);

if (import.meta.main) await command.parse(Deno.args);

#!/usr/bin/env -S deno run --allow-read --allow-net

/**
 * 模块职责：`fr-graph` 的命令行入口，用 `@cliffy/command` 定义 `serve` 子命令与
 * `--artifact` / `--host` / `--port` 选项，交给 `Deno.serve` 托管前端，并在收到
 * `SIGINT` / `SIGTERM` 时优雅退出。
 */

import { Command } from "@cliffy/command";
import { gray, green, red, yellow } from "@std/fmt/colors";
import { resolve } from "@std/path";
import { createGraphApplication } from "./app.ts";
import pkg from "../version.json" with { type: "json" };

const { version } = pkg;

/**
 * 启动 HTTP 服务并阻塞运行，直到收到退出信号。
 *
 * @param options `artifact` 缺省为进程工作目录下的 `build/flyruler`；`host` 与 `port`
 *   决定监听地址，两者只影响监听本身。
 * @returns 服务进入监听后，本函数在收到信号前不会返回；退出时直接调用 `Deno.exit`。
 * @throws 产物无法发现或校验失败时，`createGraphApplication` 抛出 `Error`，进程以非零码结束。
 */
async function runServer(options: {
  artifact?: string;
  host: string;
  port: number;
}) {
  const { host, port } = options;
  const artifactPath = options.artifact
    ? resolve(Deno.cwd(), options.artifact)
    : resolve(Deno.cwd(), "build", "flyruler");

  const rootDir = resolve(import.meta.dirname!, "..");

  const { app, artifactPath: selectedArtifactPath, close } =
    await createGraphApplication({
      artifactPath,
      rootDir,
      host,
      port,
    });

  const controller = new AbortController();

  const server = Deno.serve(
    {
      hostname: host,
      port,
      signal: controller.signal,
      onListen({ hostname, port }) {
        console.log(`\n${green("✓")} FlyRuler Graph server running`);
        console.log(`  ${gray("URL:")}    http://${hostname}:${port}`);
        console.log(`  ${gray("Artifact:")} ${selectedArtifactPath}\n`);
      },
    },
    app.fetch,
  );

  let shuttingDown = false;

  /**
   * 处理一次退出信号：中止监听、等待服务收尾并释放产物访问；超过 5 秒仍在收尾时强制退出。
   *
   * @param signal 触发退出的信号名，仅用于日志。
   */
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

/** `serve` 子命令：解析产物路径与监听参数后启动服务。 */
const serveCommand = new Command()
  .description("Start the FlyRuler Graph server")
  .option(
    "--artifact <path:string>",
    "Artifact or build directory; defaults to build/flyruler and selects its newest artifact",
  )
  .option("--host <host:string>", "Host to bind the server to", {
    default: "127.0.0.1",
  })
  .option("--port <port:number>", "Port to listen on", {
    default: 18001,
  })
  .action((options) => runServer(options));

/** 顶层 `fr-graph` 命令：注册版本、默认子命令 `serve`，并开始解析 `Deno.args`。 */
new Command()
  .name("fr-graph")
  .version(version)
  .description(
    "Visual system graph editor for FlyRuler — browse and inspect model topology.",
  )
  .default("serve")
  .command("serve", serveCommand)
  .parse(Deno.args);

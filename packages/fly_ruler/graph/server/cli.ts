#!/usr/bin/env -S deno run --allow-read --allow-net

import { Command } from "@cliffy/command";
import { gray, green, red, yellow } from "@std/fmt/colors";
import { resolve } from "@std/path";
import { createGraphApplication } from "./app.ts";
import pkg from "../version.json" with { type: "json" };

const { version } = pkg;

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

new Command()
  .name("fr-graph")
  .version(version)
  .description(
    "Visual system graph editor for FlyRuler — browse and inspect model topology.",
  )
  .default("serve")
  .command("serve", serveCommand)
  .parse(Deno.args);

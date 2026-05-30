#!/usr/bin/env -S deno run --allow-read --allow-net

import { gray, green, red, yellow } from "@std/fmt/colors";
import { resolve } from "@std/path";
import { createGraphApplication } from "./app.ts";
import pkg from "../version.json" with { type: "json" };

const { version } = pkg;

function printHelp(): never {
  console.log(`
${green("fr-graph")} ${gray(`v${version}`)}

${green("Usage:")} fr-graph --file <path> [--host <host>] [--port <port>]

${green("Options:")}
  ${yellow("--file")} <path>  Path to the system JSON file (required)
  ${yellow("--host")} <host>  Host to bind the server to ${gray("(default: 127.0.0.1)")}
  ${yellow("--port")} <port>  Port to listen on ${gray("(default: 18001)")}
  ${yellow("--version")}       Show version
  ${yellow("--help")}          Show this help message
`);
  Deno.exit(0);
}

// Parse arguments
const args = Deno.args;
let filePath: string | undefined;
let host = "127.0.0.1";
let port = 18001;

for (let i = 0; i < args.length; i++) {
  switch (args[i]) {
    case "--file":
      filePath = args[++i];
      break;
    case "--host":
      host = args[++i];
      break;
    case "--port":
      port = Number(args[++i]);
      break;
    case "--version":
      console.log(`fr-graph v${version}`);
      Deno.exit(0);
    case "--help":
    case "-h":
      printHelp();
    default:
      console.error(`${red("✗")} Unknown option: ${args[i]}`);
      Deno.exit(1);
  }
}

if (!filePath) {
  console.error(`${red("✗")} --file is required`);
  printHelp();
}

filePath = resolve(Deno.cwd(), filePath);
const rootDir = resolve(import.meta.dirname!, "..");

const { app, close } = await createGraphApplication({
  filePath,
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
      console.log(`  ${gray("File:")}   ${filePath}\n`);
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

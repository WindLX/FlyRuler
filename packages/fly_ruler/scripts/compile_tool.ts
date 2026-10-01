import { pathToFileURL } from "node:url";

const packageRoot = new URL("../", import.meta.url);
const tool = Deno.args[0];

if (tool !== "graph" && tool !== "plot") {
  throw new Error("usage: deno run -A compile_tool.ts graph|plot");
}

const source = new URL(`${tool}/`, packageRoot);
const outputDirectory = new URL("build/wheel-data/scripts/", packageRoot);
const stage = await Deno.makeTempDir({ prefix: `fly-ruler-${tool}-` });
const stageUrl = pathToFileURL(`${stage}/`);
const executableName = `fr-${tool}${Deno.build.os === "windows" ? ".exe" : ""}`;
const target = {
  "linux-x86_64": "x86_64-unknown-linux-gnu",
  "linux-aarch64": "aarch64-unknown-linux-gnu",
  "darwin-x86_64": "x86_64-apple-darwin",
  "darwin-aarch64": "aarch64-apple-darwin",
  "windows-x86_64": "x86_64-pc-windows-msvc",
}[
  `${Deno.build.os}-${Deno.build.arch}` as
    | "linux-x86_64"
    | "linux-aarch64"
    | "darwin-x86_64"
    | "darwin-aarch64"
    | "windows-x86_64"
];

if (target === undefined) {
  throw new Error(
    `unsupported Deno target: ${Deno.build.os} ${Deno.build.arch}`,
  );
}

await Deno.mkdir(outputDirectory, { recursive: true });
const outputPath = `${await Deno.realPath(outputDirectory)}/${executableName}`;
await Deno.remove(outputPath).catch((error: unknown) => {
  if (!(error instanceof Deno.errors.NotFound)) throw error;
});

async function copyDirectory(from: URL, to: URL): Promise<void> {
  await Deno.mkdir(to, { recursive: true });
  for await (const entry of Deno.readDir(from)) {
    const childFrom = new URL(
      `${entry.name}${entry.isDirectory ? "/" : ""}`,
      from,
    );
    const childTo = new URL(`${entry.name}${entry.isDirectory ? "/" : ""}`, to);
    if (entry.isDirectory) {
      await copyDirectory(childFrom, childTo);
    } else if (entry.isFile) {
      await Deno.copyFile(childFrom, childTo);
    }
  }
}

try {
  for (const directory of ["server", "dist"]) {
    await copyDirectory(
      new URL(`${directory}/`, source),
      new URL(`${directory}/`, stageUrl),
    );
  }
  for (
    const [from, to] of [
      ["deno.runtime.jsonc", "deno.jsonc"],
      ["deno.runtime.lock", "deno.lock"],
      ["version.json", "version.json"],
    ]
  ) {
    await Deno.copyFile(new URL(from, source), new URL(to, stageUrl));
  }
  if (tool === "plot") {
    await copyDirectory(
      new URL("src/types/", source),
      new URL("src/types/", stageUrl),
    );
  }

  const permissions = ["--allow-read", "--allow-net"];
  if (tool === "plot") {
    permissions.push("--allow-write", "--allow-env", "--allow-ffi");
  }
  const excludes: string[] = [];
  const lockPath = new URL("deno.lock", stageUrl);
  const lockContents = await Deno.readTextFile(lockPath);
  if (tool === "plot" && Deno.build.os === "linux") {
    const platform = `linux-${Deno.build.arch === "aarch64" ? "arm64" : "x64"}`;
    const lock: unknown = JSON.parse(lockContents);
    if (
      typeof lock !== "object" || lock === null || !("npm" in lock) ||
      typeof lock.npm !== "object" || lock.npm === null
    ) {
      throw new Error("Plot runtime lock has no npm package table");
    }
    const bindingPrefix = `@duckdb/node-bindings-${platform}-musl@`;
    const bindings = Object.keys(lock.npm).filter((name) =>
      name.startsWith(bindingPrefix)
    );
    if (bindings.length !== 1) {
      throw new Error(
        `expected one locked non-target DuckDB binding for ${platform}-musl, found ${bindings.length}`,
      );
    }
    const bindingVersion = bindings[0].slice(bindingPrefix.length);
    const bindingDirectory =
      `@duckdb+node-bindings-${platform}-musl@${bindingVersion}`;
    const packageName = `@duckdb/node-bindings-${platform}-musl`;
    const library =
      `node_modules/.deno/${bindingDirectory}/node_modules/${packageName}/libduckdb.so`;
    excludes.push(library);
    const nativeModule =
      `node_modules/.deno/${bindingDirectory}/node_modules/${packageName}/duckdb.node`;
    excludes.push(nativeModule);
  }
  const result = await new Deno.Command(Deno.execPath(), {
    args: [
      "compile",
      "--target",
      target,
      "--config",
      "deno.jsonc",
      "--lock",
      "deno.lock",
      "--include",
      "dist/",
      "--self-extracting",
      ...excludes.flatMap((path) => ["--exclude", path]),
      ...permissions,
      "-o",
      outputPath,
      "server/cli.ts",
    ],
    cwd: stage,
  }).output();
  if (result.code !== 0) {
    throw new Error(new TextDecoder().decode(result.stderr));
  }
  if (await Deno.readTextFile(lockPath) !== lockContents) {
    throw new Error("Deno compile changed the checked-in runtime lock");
  }
  if (tool === "plot" && Deno.build.os === "linux") {
    for (const path of excludes) {
      const info = await Deno.stat(new URL(path, stageUrl));
      if (!info.isFile) {
        throw new Error(`DuckDB native artifact is not a file: ${path}`);
      }
    }
  }
} finally {
  await Deno.remove(stage, { recursive: true });
}

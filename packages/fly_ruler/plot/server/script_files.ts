/** CLI 关联的脚本工作区：登记文件、乐观保存及变化通知；不接受任意路径。 */
import { basename, dirname, join, relative, resolve } from "@std/path";
import { createHttpError } from "./schema.ts";

import type { ScriptFile } from "../src/types/index.ts";

async function removeTemporary(path: string) {
  try {
    await Deno.remove(path);
  } catch (error) {
    if (!(error instanceof Deno.errors.NotFound)) throw error;
  }
}

export async function createScriptFiles(entry?: string) {
  const entryPath = entry ? resolve(entry) : undefined;
  const root = entryPath ? dirname(entryPath) : undefined;
  let registry = new Map<string, string>();
  let watcher: Deno.FsWatcher | undefined;
  let watchTask: Promise<void> | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let queue = Promise.resolve();

  async function list() {
    const next = new Map<string, string>();
    async function visit(directory: string) {
      for await (const file of Deno.readDir(directory)) {
        if (
          file.isSymlink || file.name === "node_modules" ||
          file.name.startsWith(".")
        ) continue;
        const path = join(directory, file.name);
        if (file.isDirectory) await visit(path);
        else if (file.isFile && /\.(?:ts|mts|tsx)$/.test(file.name)) {
          next.set(relative(root!, path).replaceAll("\\", "/"), path);
        }
      }
    }
    if (root) {
      try {
        await visit(root);
      } catch (error) {
        if (!(error instanceof Deno.errors.NotFound)) throw error;
      }
    }
    registry = next;
    return {
      entry: entryPath ? basename(entryPath) : null,
      files: [...next.keys()].sort(),
    };
  }

  async function read(id: string): Promise<ScriptFile> {
    const path = registry.get(id);
    if (!path) throw createHttpError(404, "Unknown script file");
    const realRoot = await Deno.realPath(root!);
    const actual = await Deno.realPath(path);
    if (actual !== join(realRoot, id)) {
      throw createHttpError(403, "Script symlinks are not editable");
    }
    const content = await Deno.readTextFile(actual);
    const digest = await crypto.subtle.digest(
      "SHA-256",
      new TextEncoder().encode(content),
    );
    const revision = [...new Uint8Array(digest)].map((x) =>
      x.toString(16).padStart(2, "0")
    ).join("");
    return { id, content, revision, readonly: basename(id) === "plot-api.ts" };
  }

  function save(
    id: string,
    content: string,
    revision: string,
  ): Promise<ScriptFile> {
    const action = queue.then(async () => {
      const current = await read(id);
      if (current.readonly) {
        throw createHttpError(403, "plot-api.ts is read-only");
      }
      if (current.revision !== revision) {
        throw createHttpError(
          409,
          "Script changed on disk; compare or reload before saving",
        );
      }
      const path = registry.get(id)!;
      const temporary = await Deno.makeTempFile({
        dir: dirname(path),
        prefix: ".fr-plot-save-",
      });
      try {
        await Deno.writeTextFile(temporary, content);
        // 外部编辑器也可能在临时文件写入期间保存。
        if ((await read(id)).revision !== revision) {
          throw createHttpError(409, "Script changed on disk");
        }
        await Deno.rename(temporary, path);
      } finally {
        await removeTemporary(temporary);
      }
      return await read(id);
    });
    queue = action.then(() => undefined, () => undefined);
    return action;
  }

  function watch(onChange: () => void) {
    if (!root) return;
    try {
      watcher = Deno.watchFs(root, { recursive: true });
    } catch (error) {
      if (error instanceof Deno.errors.NotFound) return;
      throw error;
    }
    const active = watcher;
    watchTask = (async () => {
      for await (const event of active) {
        if (!event.paths.some((path) => /\.(?:ts|mts|tsx)$/.test(path))) {
          continue;
        }
        clearTimeout(timer);
        timer = setTimeout(onChange, 300);
      }
    })();
  }
  await list();
  return {
    list,
    read,
    save,
    watch,
    entryPath,
    async close() {
      clearTimeout(timer);
      watcher?.close();
      await watchTask;
    },
  };
}

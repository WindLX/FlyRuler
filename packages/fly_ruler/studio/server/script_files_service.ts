import { dirname } from "@std/path";
import { createHttpError } from "./schema.ts";
import type { createResourceRegistry } from "./resource_registry.ts";
type Registry = Awaited<ReturnType<typeof createResourceRegistry>>;
const hash = async (value: string) =>
  [
    ...new Uint8Array(
      await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value)),
    ),
  ].map((b) => b.toString(16).padStart(2, "0")).join("");
export function createScriptFileService(registry: Registry) {
  let queue = Promise.resolve();
  const list = (scriptId: string) => {
    const script = registry.getResource(scriptId);
    if (script.kind !== "script") {
      throw createHttpError(400, "Resource is not a script");
    }
    const files = [...registry.resources.values()].filter((r) =>
      r.kind === "script" && r.rootId === script.rootId
    ).sort((a, b) => a.path.localeCompare(b.path));
    return { entry: script.id, files: files.map((file) => file.id) };
  };
  const path = (id: string) => {
    const resource = registry.getResource(id);
    if (resource.kind !== "script") {
      throw createHttpError(400, "Resource is not a script");
    }
    if (resource.missing) {
      throw createHttpError(404, "Script resource is missing");
    }
    return resource.path;
  };
  const read = async (id: string) => {
    const file = path(id);
    const info = await Deno.lstat(file);
    if (info.isSymlink || !info.isFile || await Deno.realPath(file) !== file) {
      throw createHttpError(
        403,
        "Registered script must remain a regular file",
      );
    }
    const resource = registry.getResource(id);
    const content = await Deno.readTextFile(file);
    return {
      id,
      content,
      revision: await hash(content),
      readonly: resource.name === "plot-api.ts" ||
        resource.name.endsWith(".d.ts"),
    };
  };
  const save = (id: string, content: string, revision: string) => {
    const action = queue.then(async () => {
      const current = await read(id);
      if (current.readonly) {
        throw createHttpError(403, "Type definition files are read-only");
      }
      if (current.revision !== revision) {
        throw createHttpError(
          409,
          "Script changed on disk; reload before saving",
        );
      }
      const file = registry.getResource(id);
      const temporary = await Deno.makeTempFile({
        dir: dirname(file.path),
        prefix: ".studio-save-",
      });
      try {
        await Deno.writeTextFile(temporary, content);
        if ((await read(id)).revision !== revision) {
          throw createHttpError(409, "Script changed on disk");
        }
        await Deno.rename(temporary, file.path);
      } catch (error) {
        try {
          await Deno.remove(temporary);
        } catch (cleanupError) {
          if (!(cleanupError instanceof Deno.errors.NotFound)) {
            throw new AggregateError(
              [error, cleanupError],
              "Script save failed and its temporary file could not be removed",
              { cause: cleanupError },
            );
          }
        }
        throw error;
      }
      return await read(id);
    });
    queue = action.then(() => undefined, () => undefined);
    return action;
  };
  return { list, read, save, path };
}

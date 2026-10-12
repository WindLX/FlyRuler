import { basename, dirname, extname, join, relative, resolve } from "@std/path";
import { createDataAccess } from "./data.ts";
import { createHttpError } from "./schema.ts";
import { discoverLocalScriptModules } from "./script.ts";
import type {
  ResourceCatalog,
  ResourceRoot,
  StudioResource,
  StudioWorkspace,
} from "../src/types/studio.ts";
import type { PlotContext, PlotSource } from "../src/types/index.ts";

const hash = async (value: string) =>
  [
    ...new Uint8Array(
      await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value)),
    ),
  ].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 20);
const scriptExtension = /\.(?:ts|mts|tsx)$/;
const ignoredDirectories = new Set([
  ".git",
  "node_modules",
  ".venv",
  "__pycache__",
]);
export type StudioEventType =
  | "catalogChanged"
  | "scriptChanged"
  | "resourcesChanged";
export type StudioEventHandler = (
  type: StudioEventType,
  sources: string[],
) => void;
export async function createResourceRegistry(rootDir: string) {
  const roots = new Map<string, ResourceRoot>();
  const resources = new Map<string, StudioResource>();
  const known = new Map<string, StudioResource>();
  const identityIds = new Map<string, string>();
  const dataPaths = new Map<string, string>();
  const data = await createDataAccess(resolve(rootDir), dataPaths);
  const watchers = new Map<
    string,
    {
      watchers: Deno.FsWatcher[];
      task: Promise<void>;
      timer: ReturnType<typeof setTimeout> | undefined;
      pending: Set<string>;
    }
  >();
  let referenced = new Set<string>();
  const recent: string[] = [];
  let handler: StudioEventHandler | undefined;
  const touchRecent = (path: string) => {
    const existing = recent.indexOf(path);
    if (existing >= 0) recent.splice(existing, 1);
    recent.unshift(path);
    recent.splice(10);
  };
  const catalog = (): ResourceCatalog => ({
    roots: [...roots.values()],
    resources: [...resources.values()].sort((a, b) =>
      a.path.localeCompare(b.path)
    ),
  });
  const refresh = async () => {
    const nextResources = new Map<string, StudioResource>();
    const nextKnown = new Map(known);
    const nextDataPaths = new Map<string, string>();
    const seenPaths = new Set<string>();
    for (const root of roots.values()) {
      let info: Deno.FileInfo;
      try {
        info = await Deno.lstat(root.path);
      } catch (error) {
        if (error instanceof Deno.errors.NotFound) continue;
        throw error;
      }
      if (info.isSymlink) {
        throw createHttpError(
          400,
          `Resource root cannot be a symlink: ${root.path}`,
        );
      }
      const add = async (path: string, rel: string) => {
        const ext = extname(path).toLowerCase();
        const kind: StudioResource["kind"] | null = ext === ".parquet"
          ? "data"
          : scriptExtension.test(path)
          ? "script"
          : basename(path) === "manifest.json"
          ? "model"
          : null;
        if (!kind) return;
        const canonical = await Deno.realPath(path);
        if (seenPaths.has(canonical)) return;
        seenPaths.add(canonical);
        const id = identityIds.get(`${root.id}\0${rel}`) ??
          await hash(canonical);
        if (nextResources.has(id)) return;
        const resource: StudioResource = {
          id,
          rootId: root.id,
          path,
          relativePath: rel,
          name: basename(path),
          kind,
          missing: false,
        };
        nextResources.set(id, resource);
        nextKnown.set(id, resource);
        if (kind === "data") nextDataPaths.set(id, path);
      };
      if (root.kind === "file") {
        if (scriptExtension.test(root.path)) {
          for (const path of await discoverLocalScriptModules(root.path)) {
            await add(
              path,
              relative(dirname(root.path), path).replaceAll("\\", "/"),
            );
          }
        } else await add(root.path, basename(root.path));
        continue;
      }
      const walk = async (dir: string): Promise<void> => {
        for await (const entry of Deno.readDir(dir)) {
          if (entry.isSymlink) continue;
          const path = join(dir, entry.name);
          if (entry.isDirectory) {
            if (!ignoredDirectories.has(entry.name)) await walk(path);
          } else if (entry.isFile) {
            await add(path, relative(root.path, path).replaceAll("\\", "/"));
          }
        }
      };
      if (info.isDirectory) await walk(root.path);
    }
    for (const [id, resource] of nextKnown) {
      if (!nextResources.has(id) && referenced.has(id)) {
        if (!resource.path) {
          nextResources.set(id, { ...resource, missing: true });
          continue;
        }
        try {
          await Deno.stat(resource.path);
        } catch (error) {
          if (error instanceof Deno.errors.NotFound) {
            nextResources.set(id, { ...resource, missing: true });
          } else throw error;
        }
      }
    }
    resources.clear();
    for (const [id, resource] of nextResources) resources.set(id, resource);
    dataPaths.clear();
    for (const [id, path] of nextDataPaths) dataPaths.set(id, path);
    known.clear();
    for (const [id, resource] of nextKnown) known.set(id, resource);
  };
  const fileWatchTargets = async (root: ResourceRoot): Promise<Set<string>> => {
    const targets = new Set<string>([root.path]);
    if (root.path.toLowerCase().endsWith(".parquet")) {
      targets.add(`${root.path.slice(0, -8)}_metadata.json`);
    }
    if (scriptExtension.test(root.path)) {
      for (const path of await discoverLocalScriptModules(root.path)) {
        targets.add(path);
      }
    }
    if (basename(root.path) === "manifest.json") {
      const queue = [root.path];
      const seen = new Set<string>();
      while (queue.length) {
        const manifestPath = queue.shift();
        if (!manifestPath || seen.has(manifestPath)) continue;
        seen.add(manifestPath);
        let document: Record<string, unknown>;
        try {
          document = JSON.parse(await Deno.readTextFile(manifestPath));
        } catch (error) {
          if (error instanceof Deno.errors.NotFound) continue;
          throw error;
        }
        if (typeof document.files === "object" && document.files !== null) {
          for (const value of Object.values(document.files)) {
            const path = typeof value === "string"
              ? value
              : typeof value === "object" && value !== null &&
                  "path" in value && typeof value.path === "string"
              ? value.path
              : null;
            if (path) targets.add(resolve(dirname(manifestPath), path));
          }
        }
        if (
          typeof document.dependencies === "object" &&
          document.dependencies !== null
        ) {
          for (const value of Object.values(document.dependencies)) {
            if (typeof value !== "string") continue;
            const dependency = resolve(dirname(manifestPath), value);
            targets.add(dependency);
            try {
              const info = await Deno.lstat(dependency);
              if (!info.isFile || info.isSymlink) continue;
            } catch (error) {
              if (error instanceof Deno.errors.NotFound) continue;
              throw error;
            }
            queue.push(dependency);
          }
        }
      }
    }
    return targets;
  };
  const startWatch = async (root: ResourceRoot) => {
    if (watchers.has(root.id)) return;
    const targets = root.kind === "file"
      ? await fileWatchTargets(root)
      : new Set([root.path]);
    const watchPaths = root.kind === "directory"
      ? [root.path]
      : [...new Set([...targets].map(dirname))];
    const activeWatchers = watchPaths.map((path) =>
      Deno.watchFs(path, { recursive: root.kind === "directory" })
    );
    const state = {
      watchers: activeWatchers,
      timer: undefined as ReturnType<typeof setTimeout> | undefined,
      pending: new Set<string>(),
      task: Promise.resolve(),
    };
    state.task = Promise.all(activeWatchers.map(async (watcher) => {
      for await (const event of watcher) {
        for (const changed of event.paths) {
          if (root.kind === "file" && !targets.has(resolve(changed))) continue;
          const parts = relative(root.path, changed).split(/[\\/]/);
          if (
            root.kind === "directory" &&
            parts.some((part) => ignoredDirectories.has(part))
          ) continue;
          state.pending.add(changed);
        }
        if (!state.pending.size) continue;
        clearTimeout(state.timer);
        state.timer = setTimeout(async () => {
          state.timer = undefined;
          await refresh();
          const changes = [...state.pending];
          state.pending.clear();
          const sources = new Set<string>();
          const scripts = new Set<string>();
          for (const changed of changes) {
            const file = basename(changed);
            const parquet = file.endsWith("_metadata.json")
              ? `${changed.slice(0, -14)}.parquet`
              : file.endsWith(".parquet")
              ? changed
              : null;
            if (parquet) {
              const registered = [...resources.values()].find((r) =>
                r.kind === "data" && resolve(r.path) === resolve(parquet)
              );
              if (registered) sources.add(registered.id);
            }
            if (scriptExtension.test(file)) {
              const script = [...resources.values()].find((resource) =>
                resource.kind === "script" &&
                resolve(resource.path) === resolve(changed)
              );
              if (script) scripts.add(script.id);
            }
          }
          if (sources.size) handler?.("catalogChanged", [...sources]);
          if (scripts.size) handler?.("scriptChanged", [...scripts]);
          handler?.("resourcesChanged", []);
        }, 150);
      }
    })).then(() => undefined);
    watchers.set(root.id, state);
  };
  const addRoots = async (paths: string[], preferredIds?: string[]) => {
    for (const [index, input] of paths.entries()) {
      const path = resolve(input);
      let info: Deno.FileInfo;
      try {
        info = await Deno.lstat(path);
      } catch (error) {
        if (error instanceof Deno.errors.NotFound) {
          throw createHttpError(404, `Resource path does not exist: ${path}`);
        }
        throw error;
      }
      if (info.isSymlink || (!info.isFile && !info.isDirectory)) {
        throw createHttpError(400, `Unsupported resource root: ${path}`);
      }
      const canonical = await Deno.realPath(path);
      if (canonical !== path) {
        throw createHttpError(
          400,
          `Resource root traverses a symlink: ${path}`,
        );
      }
      const kind = info.isFile ? "file" : "directory";
      const id = preferredIds?.[index] ?? await hash(`${kind}\0${canonical}`);
      const root = { id, path: canonical, kind } as ResourceRoot;
      touchRecent(kind === "directory" ? canonical : dirname(canonical));
      try {
        await startWatch(root);
      } catch (error) {
        roots.delete(id);
        throw error;
      }
      roots.set(id, root);
    }
    await refresh();
    return catalog();
  };
  const restoreRoots = async (saved: ResourceRoot[]) => {
    const present: ResourceRoot[] = [];
    for (const root of saved) {
      try {
        const info = await Deno.lstat(root.path);
        if (
          info.isSymlink || (!info.isFile && !info.isDirectory)
        ) throw createHttpError(422, `Invalid restored root: ${root.path}`);
        present.push({ ...root, path: await Deno.realPath(root.path) });
      } catch (error) {
        if (error instanceof Deno.errors.NotFound) roots.set(root.id, root);
        else throw error;
      }
    }
    if (present.length) {
      await addRoots(
        present.map((r) => r.path),
        present.map((r) => r.id),
      );
    }
    await refresh();
  };
  const replaceRoots = async (
    saved: ResourceRoot[],
    savedResources: StudioWorkspace["resources"],
  ) => {
    for (const state of watchers.values()) {
      clearTimeout(state.timer);
      for (const watcher of state.watchers) watcher.close();
    }
    await Promise.all([...watchers.values()].map((state) => state.task));
    watchers.clear();
    roots.clear();
    resources.clear();
    known.clear();
    dataPaths.clear();
    identityIds.clear();
    const present: ResourceRoot[] = [];
    for (const root of saved) {
      let canonical = root.path;
      try {
        const info = await Deno.lstat(root.path);
        if (info.isSymlink || (!info.isFile && !info.isDirectory)) {
          throw createHttpError(422, `Invalid workspace root: ${root.path}`);
        }
        canonical = await Deno.realPath(root.path);
        present.push({ ...root, path: canonical });
      } catch (error) {
        if (!(error instanceof Deno.errors.NotFound)) throw error;
        roots.set(root.id, { ...root, path: canonical });
      }
    }
    for (const resource of savedResources) {
      const root = present.find((item) => item.id === resource.rootId) ??
        saved.find((item) => item.id === resource.rootId);
      if (!root) {
        known.set(resource.id, { ...resource, path: "", missing: true });
        continue;
      }
      const path = root.kind === "file"
        ? join(dirname(root.path), resource.relativePath)
        : join(root.path, resource.relativePath);
      identityIds.set(`${root.id}\0${resource.relativePath}`, resource.id);
      known.set(resource.id, { ...resource, path, missing: true });
    }
    for (const root of present) {
      roots.set(root.id, root);
      await startWatch(root);
      touchRecent(root.kind === "directory" ? root.path : dirname(root.path));
    }
    await refresh();
  };
  const removeRoot = async (id: string) => {
    roots.delete(id);
    for (const [resourceId, resource] of known) {
      if (resource.rootId === id) {
        known.delete(resourceId);
        identityIds.delete(`${id}\0${resource.relativePath}`);
      }
    }
    const state = watchers.get(id);
    if (state) {
      clearTimeout(state.timer);
      for (const watcher of state.watchers) watcher.close();
      await state.task;
      watchers.delete(id);
    }
    await refresh();
    return catalog();
  };
  const relocateRoot = async (id: string, input: string) => {
    const previous = rootFor(id);
    const path = resolve(input);
    let info: Deno.FileInfo;
    try {
      info = await Deno.lstat(path);
    } catch (error) {
      if (error instanceof Deno.errors.NotFound) {
        throw createHttpError(404, `Resource path does not exist: ${path}`);
      }
      throw error;
    }
    if (
      info.isSymlink ||
      (previous.kind === "file" ? !info.isFile : !info.isDirectory)
    ) {
      throw createHttpError(400, "Relocated resource root must keep its kind");
    }
    const canonical = await Deno.realPath(path);
    if (canonical !== path) {
      throw createHttpError(400, `Resource root traverses a symlink: ${path}`);
    }
    const state = watchers.get(id);
    if (state) {
      clearTimeout(state.timer);
      for (const watcher of state.watchers) watcher.close();
      await state.task;
      watchers.delete(id);
    }
    const nextRoot: ResourceRoot = { ...previous, path: canonical };
    const items = new Map([...known, ...resources]);
    for (const resource of items.values()) {
      if (resource.rootId !== id) continue;
      const isEntry = previous.kind === "file" &&
        resource.relativePath === basename(previous.path);
      const relativePath = isEntry
        ? basename(canonical)
        : resource.relativePath;
      identityIds.delete(`${id}\0${resource.relativePath}`);
      identityIds.set(`${id}\0${relativePath}`, resource.id);
      known.set(resource.id, {
        ...resource,
        relativePath,
        name: isEntry ? basename(canonical) : resource.name,
        path: previous.kind === "file"
          ? join(dirname(canonical), relativePath)
          : join(canonical, relativePath),
        missing: true,
      });
    }
    roots.set(id, nextRoot);
    await startWatch(nextRoot);
    touchRecent(previous.kind === "directory" ? canonical : dirname(canonical));
    await refresh();
    return catalog();
  };
  const rootFor = (id: string) => {
    const value = roots.get(id);
    if (!value) throw createHttpError(404, "Unknown resource root");
    return value;
  };
  const getResource = (id: string) => {
    const value = resources.get(id);
    if (!value) throw createHttpError(404, "Unknown resource");
    return value;
  };
  const browse = async (input: string) => {
    const path = resolve(input || Deno.cwd());
    let info: Deno.FileInfo;
    try {
      info = await Deno.lstat(path);
    } catch (error) {
      if (error instanceof Deno.errors.NotFound) {
        throw createHttpError(404, "Directory does not exist");
      }
      throw error;
    }
    if (info.isSymlink) {
      throw createHttpError(403, "Cannot browse through a directory symlink");
    }
    if (!info.isDirectory) {
      throw createHttpError(400, "Browse path is not a directory");
    }
    if (await Deno.realPath(path) !== path) {
      throw createHttpError(403, "Cannot browse through a directory symlink");
    }
    touchRecent(path);
    const entries: {
      name: string;
      path: string;
      kind: "file" | "directory";
    }[] = [];
    for await (const entry of Deno.readDir(path)) {
      if (!entry.isSymlink && (entry.isFile || entry.isDirectory)) {
        entries.push({
          name: entry.name,
          path: join(path, entry.name),
          kind: entry.isDirectory ? "directory" : "file",
        });
      }
    }
    entries.sort((a, b) => a.name.localeCompare(b.name));
    return { path, parent: dirname(path), entries, recent: [...recent] };
  };
  const collectContext = async (): Promise<PlotContext> => {
    const summaries = await data.listFiles();
    const sources: PlotSource[] = await Promise.all(
      summaries.map(async (summary) => {
        const resource = getResource(summary.id);
        return {
          ...summary,
          name: resource.relativePath,
          rootId: resource.rootId,
          relativePath: resource.relativePath,
          path: resource.path,
          structure: await data.getStructure(summary.id),
        };
      }),
    );
    return { roots: [...roots.values()], sources };
  };
  const close = async () => {
    for (const state of watchers.values()) {
      clearTimeout(state.timer);
      for (const watcher of state.watchers) watcher.close();
    }
    await Promise.all([...watchers.values()].map((state) => state.task));
    watchers.clear();
    await data.close();
  };
  return {
    roots,
    resources,
    known,
    data,
    catalog,
    addRoots,
    restoreRoots,
    replaceRoots,
    removeRoot,
    relocateRoot,
    rootFor,
    getResource,
    browse,
    collectContext,
    refresh,
    seedKnown: (items: StudioResource[]) => {
      for (const item of items) known.set(item.id, item);
    },
    seedIdentity: (id: string, rootId: string, relativePath: string) =>
      identityIds.set(`${rootId}\0${relativePath}`, id),
    setReferenced: (ids: Iterable<string>) => {
      referenced = new Set(ids);
    },
    onChange: (next: StudioEventHandler) => {
      handler = next;
    },
    close,
  };
}

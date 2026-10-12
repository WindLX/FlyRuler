import { dirname, join, relative, resolve } from "@std/path";
import { parsePlotView } from "../src/types/view.ts";
import { createHttpError } from "./schema.ts";
import { getCacheDir } from "./cache.ts";
import type {
  ResourceRoot,
  StudioDocument,
  StudioWorkspace,
} from "../src/types/studio.ts";
import type { createResourceRegistry } from "./resource_registry.ts";
type Registry = Awaited<ReturnType<typeof createResourceRegistry>>;
const object = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
function validate(value: unknown): StudioWorkspace {
  if (
    !object(value) || value.version !== 1 || !Array.isArray(value.roots) ||
    !Array.isArray(value.resources) || !Array.isArray(value.documents) ||
    !(value.layout === null || object(value.layout)) ||
    !(value.activeDocumentId === null ||
      typeof value.activeDocumentId === "string")
  ) throw createHttpError(422, "Invalid Studio workspace");
  const roots = value.roots.map((root): ResourceRoot => {
    if (
      !object(root) || typeof root.id !== "string" ||
      typeof root.path !== "string" ||
      (root.kind !== "file" && root.kind !== "directory")
    ) throw createHttpError(422, "Invalid workspace root");
    return { id: root.id, path: root.path, kind: root.kind };
  });
  const resources = value.resources.map(
    (item): StudioWorkspace["resources"][number] => {
      if (
        !object(item) || typeof item.id !== "string" ||
        typeof item.rootId !== "string" ||
        typeof item.relativePath !== "string" ||
        typeof item.name !== "string" ||
        !(item.kind === "data" || item.kind === "script" ||
          item.kind === "model")
      ) throw createHttpError(422, "Invalid workspace resource");
      return {
        id: item.id,
        rootId: item.rootId,
        relativePath: item.relativePath,
        name: item.name,
        kind: item.kind,
      };
    },
  );
  const documents = value.documents.map((item): StudioDocument => {
    if (
      !object(item) || typeof item.id !== "string" ||
      typeof item.title !== "string"
    ) throw createHttpError(422, "Invalid workspace document");
    if (item.kind === "plot") {
      if (typeof item.dirty !== "boolean") {
        throw createHttpError(422, "Invalid plot document");
      }
      return {
        ...item,
        id: item.id,
        title: item.title,
        kind: "plot",
        view: parsePlotView(item.view),
        dirty: item.dirty,
      } as StudioDocument;
    }
    if (item.kind === "script" && typeof item.resourceId === "string") {
      return {
        ...item,
        id: item.id,
        title: item.title,
        kind: "script",
        resourceId: item.resourceId,
      } as StudioDocument;
    }
    if (
      item.kind === "model" && typeof item.resourceId === "string" &&
      Array.isArray(item.pathStack) && item.pathStack.every((part) =>
        typeof part === "string"
      )
    ) {
      return {
        ...item,
        id: item.id,
        title: item.title,
        kind: "model",
        resourceId: item.resourceId,
        pathStack: item.pathStack,
      } as StudioDocument;
    }
    throw createHttpError(422, "Invalid workspace document");
  });
  return {
    version: 1,
    roots,
    resources,
    documents,
    layout: value.layout as Record<string, unknown> | null,
    activeDocumentId: value.activeDocumentId as string | null,
  };
}
function referenced(workspace: StudioWorkspace): Set<string> {
  const ids = new Set<string>();
  for (const doc of workspace.documents) {
    if (doc.kind === "plot") {
      for (const run of doc.view.runs) ids.add(run.sourceId);
      for (const chart of doc.view.charts) {
        for (const style of chart.curveStyles) {
          const key: unknown = JSON.parse(style.curveKey);
          if (Array.isArray(key) && typeof key[0] === "string") {
            ids.add(key[0]);
          }
        }
      }
    } else ids.add(doc.resourceId);
  }
  return ids;
}
export function createWorkspaceStore(
  registry: Registry,
  cacheDir?: string,
) {
  const base = cacheDir ?? getCacheDir();
  const cachePath = join(base, "workspace.json");
  let current: StudioWorkspace | null = null;
  let warnings: string[] = [];
  const save = async (input: StudioWorkspace) => {
    const parsed = validate(input);
    const refs = referenced(parsed);
    const identities = new Map(
      parsed.resources.filter((resource) => refs.has(resource.id)).map((
        resource,
      ) => [resource.id, resource]),
    );
    for (const resource of registry.resources.values()) {
      identities.set(resource.id, {
        id: resource.id,
        rootId: resource.rootId,
        relativePath: resource.relativePath,
        kind: resource.kind,
        name: resource.name,
      });
    }
    current = { ...parsed, resources: [...identities.values()] };
    warnings = [];
    registry.setReferenced(refs);
    await registry.refresh();
    for (const resource of registry.resources.values()) {
      identities.set(resource.id, {
        id: resource.id,
        rootId: resource.rootId,
        relativePath: resource.relativePath,
        kind: resource.kind,
        name: resource.name,
      });
    }
    current = { ...current, resources: [...identities.values()] };
    await Deno.mkdir(base, { recursive: true });
    await Deno.writeTextFile(
      cachePath,
      JSON.stringify(current, null, 2) + "\n",
    );
    return current;
  };
  const restore = async () => {
    try {
      const parsed = validate(JSON.parse(await Deno.readTextFile(cachePath)));
      current = parsed;
      warnings = [];
      for (const root of parsed.roots) {
        try {
          await Deno.lstat(root.path);
        } catch (error) {
          if (error instanceof Deno.errors.NotFound) {
            warnings.push(`Resource root is missing: ${root.path}`);
          } else throw error;
        }
      }
      registry.setReferenced(referenced(parsed));
      for (const resource of parsed.resources) {
        registry.seedIdentity(
          resource.id,
          resource.rootId,
          resource.relativePath,
        );
      }
      await registry.replaceRoots(parsed.roots, parsed.resources);
    } catch (error) {
      if (!(error instanceof Deno.errors.NotFound)) throw error;
    }
  };
  const file = async (path: string, input?: StudioWorkspace) => {
    const target = resolve(path);
    if (input) {
      const parsed = validate(input);
      await Deno.mkdir(dirname(target), { recursive: true });
      const payload: StudioWorkspace = {
        ...parsed,
        roots: parsed.roots.map((root) => ({
          ...root,
          path: relative(dirname(target), root.path).replaceAll("\\", "/"),
        })),
        resources: [
          ...new Map(
            [
              ...parsed.resources,
              ...[...registry.resources.values()].map((
                { id, rootId, relativePath, kind, name },
              ) => ({ id, rootId, relativePath, kind, name })),
            ].map((resource) => [resource.id, resource]),
          ).values(),
        ],
      };
      await Deno.writeTextFile(target, JSON.stringify(payload, null, 2) + "\n");
      return { path: target };
    }
    const parsed = validate(JSON.parse(await Deno.readTextFile(target)));
    const roots = parsed.roots.map((root) => ({
      ...root,
      path: resolve(dirname(target), root.path),
    }));
    warnings = [];
    const rootIds = new Set(roots.map((root) => root.id));
    for (const root of roots) {
      try {
        await Deno.lstat(root.path);
      } catch (error) {
        if (error instanceof Deno.errors.NotFound) {
          warnings.push(`Resource root is missing: ${root.path}`);
        } else throw error;
      }
    }
    for (const resource of parsed.resources) {
      if (!rootIds.has(resource.rootId)) {
        warnings.push(
          `Resource root is missing for ${resource.relativePath}: ${resource.rootId}`,
        );
      }
    }
    current = { ...parsed, roots };
    registry.setReferenced(referenced(current));
    await registry.replaceRoots(roots, parsed.resources);
    return { workspace: current, warnings };
  };
  return {
    save,
    restore,
    file,
    get: () => current,
    getWarnings: () => warnings,
  };
}

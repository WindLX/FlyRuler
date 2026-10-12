import type { StudioWorkspace } from "../src/types/studio.ts";
import type { StudioEventHandler } from "./resource_registry.ts";
import { createResourceRegistry } from "./resource_registry.ts";
import { createWorkspaceStore } from "./workspace_store.ts";
import { createScriptFileService } from "./script_files_service.ts";
import { createModelArtifactService } from "./model_artifact.ts";

export type StudioSession = Awaited<ReturnType<typeof createStudioSession>>;
export async function createStudioSession(
  rootDir: string,
  cacheDir?: string,
  initialPaths: string[] = [],
) {
  const registry = await createResourceRegistry(rootDir);
  const workspace = await createWorkspaceStore(registry, cacheDir);
  await workspace.restore();
  if (initialPaths.length) await registry.addRoots(initialPaths);
  const scripts = createScriptFileService(registry);
  const models = createModelArtifactService(registry);
  let handler: StudioEventHandler | undefined;
  registry.onChange((type, sources) => {
    models.invalidate();
    handler?.(type, sources);
  });
  const addRoots = async (paths: string[]) => {
    const result = await registry.addRoots(paths);
    models.invalidate();
    return result;
  };
  const removeRoot = async (id: string) => {
    const result = await registry.removeRoot(id);
    models.invalidate();
    return result;
  };
  const relocateRoot = async (id: string, path: string) => {
    const result = await registry.relocateRoot(id, path);
    models.invalidate();
    const current = workspace.get();
    if (current) {
      await workspace.save({ ...current, roots: [...registry.roots.values()] });
    }
    return result;
  };
  const workspaceFile = async (path: string, value?: StudioWorkspace) => {
    const result = await workspace.file(path, value);
    models.invalidate();
    return result;
  };
  return {
    roots: registry.roots,
    resources: registry.resources,
    data: registry.data,
    catalog: registry.catalog,
    addRoots,
    removeRoot,
    relocateRoot,
    rootFor: registry.rootFor,
    getResource: registry.getResource,
    browse: registry.browse,
    collectContext: registry.collectContext,
    saveWorkspace: workspace.save,
    getWorkspace: workspace.get,
    getWorkspaceWarnings: workspace.getWarnings,
    workspaceFile,
    readScript: scripts.read,
    saveScript: scripts.save,
    listScripts: scripts.list,
    scriptPath: scripts.path,
    modelSnapshot: models.snapshot,
    resolveSourceArtifact: models.resolveSource,
    onChange: (next: StudioEventHandler) => {
      handler = next;
    },
    close: registry.close,
  };
}
export type WorkspaceInput = StudioWorkspace;

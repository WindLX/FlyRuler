/** 当前视图快照持久化；旧快照与已存在的模板文件原样保留。 */
import { join } from "@std/path";
import { getWorkspaceDir } from "./cache.ts";
import { parsePlotView } from "../src/types/view.ts";
import type { PlotView, WorkspaceLoad } from "../src/types/index.ts";
import { parseArtifactRoots } from "./schema.ts";
export async function createWorkspaceStore(rootDir: string, dataDir: string) {
  const hash = await crypto.subtle.digest(
    "SHA-1",
    new TextEncoder().encode(dataDir),
  );
  const id = [...new Uint8Array(hash)].map((b) =>
    b.toString(16).padStart(2, "0")
  ).join("").slice(0, 12);
  const workspacePath = join(getWorkspaceDir(), `${id}.view-v1.json`);
  /**
   * 读取当前数据目录对应的视图快照。
   *
   * @returns 视图与提示；无快照时 `view` 为 `null`。
   */
  async function load(): Promise<WorkspaceLoad> {
    try {
      return {
        view: parsePlotView(JSON.parse(await Deno.readTextFile(workspacePath))),
        warnings: [],
      };
    } catch (error) {
      if (!(error instanceof Deno.errors.NotFound)) throw error;
    }
    for (
      const oldPath of [
        join(getWorkspaceDir(), `${id}.json`),
        join(rootDir, ".runtime", "workspaces", `${id}.json`),
      ]
    ) {
      try {
        await Deno.stat(oldPath);
        return {
          view: null,
          warnings: [
            `Legacy workspace is incompatible and was preserved: ${oldPath}`,
          ],
        };
      } catch (error) {
        if (!(error instanceof Deno.errors.NotFound)) throw error;
      }
    }
    return { view: null, warnings: [] };
  }

  /**
   * 保存当前视图快照。
   *
   * `PlotView` 的共享类型尚未包含 `artifactRoots`，但落盘时必须单独保留，
   * 否则前端写入的每源产物根会在下一次读取时丢失。
   *
   * @param input 视图对象，经 `parsePlotView` 校验。
   * @returns 校验后的视图。
   */
  async function save(input: unknown): Promise<PlotView> {
    const view = parsePlotView(input);
    const artifactRoots = parseArtifactRoots(input);
    const payload = Object.keys(artifactRoots).length > 0
      ? { ...view, artifactRoots }
      : view;
    await Deno.mkdir(getWorkspaceDir(), { recursive: true });
    await Deno.writeTextFile(
      workspacePath,
      JSON.stringify(payload, null, 2) + "\n",
    );
    return view;
  }

  /**
   * 读取快照文件里的每数据源产物根覆盖。
   *
   * 直接读原始 JSON，而不经过 `parsePlotView`（该函数会丢弃未知字段）。
   *
   * @returns `sourceId` 到产物根目录的映射；文件缺失时返回空对象。
   */
  async function loadArtifactRoots(): Promise<Record<string, string>> {
    try {
      return parseArtifactRoots(
        JSON.parse(await Deno.readTextFile(workspacePath)),
      );
    } catch (error: unknown) {
      if (error instanceof Deno.errors.NotFound) {
        return {};
      }
      throw error;
    }
  }

  return { workspacePath, load, save, loadArtifactRoots };
}

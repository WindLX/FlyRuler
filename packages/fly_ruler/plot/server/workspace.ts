/**
 * 工作区快照的持久化：按数据目录绝对路径哈希隔离文件，兼容从旧 `.runtime/workspaces/` 迁移。
 */
import { join } from "@std/path";
import { z } from "zod";
import { getWorkspaceDir } from "./cache.ts";
import {
  DEFAULT_MAX_POINTS,
  type WorkspaceSnapshot,
} from "../src/types/index.ts";

/**
 * 工作区快照的校验与默认值规则；缺失字段按默认值补齐，`maxPoints` 与
 * `server/data.ts` 共用 `DEFAULT_MAX_POINTS`，保证前后端降采样默认一致。
 */
const workspaceSnapshotSchema = z.object({
  theme: z.enum(["dark", "light"]).optional(),
  leftPanelOpen: z.boolean().optional(),
  rightPanelOpen: z.boolean().optional(),
  basketOpen: z.boolean().optional(),
  loadedSourceIds: z.array(z.string()).default([]),
  activeSourceId: z.string().nullable().default(null),
  primaryBatchBySource: z.record(z.string(), z.number()).default({}),
  selectedBatchesBySource: z.record(z.string(), z.array(z.number())).default(
    {},
  ),
  charts: z
    .array(
      z.object({
        id: z.string(),
        title: z.string(),
        x: z.number(),
        y: z.number(),
        w: z.number(),
        h: z.number(),
        curveStyles: z.array(
          z.object({
            curveKey: z.string(),
            alias: z.string(),
            color: z.string(),
            linePattern: z.enum(["solid", "dashed", "dotted"]),
            lineWidth: z.number(),
            visible: z.boolean(),
          }),
        ),
        viewState: z
          .object({
            zoomStart: z.number().optional(),
            zoomEnd: z.number().optional(),
            zoomStartValue: z.number().nullable().optional(),
            zoomEndValue: z.number().nullable().optional(),
          })
          .optional(),
      }),
    )
    .default([]),
  selectedChartId: z.string().nullable().default(null),
  syncCharts: z.boolean().default(false),
  basketCurveKeys: z.array(z.string()).default([]),
  queryWindow: z
    .object({
      start: z.number(),
      end: z.number(),
    })
    .nullable()
    .default(null),
  maxPoints: z.number().default(DEFAULT_MAX_POINTS),
});

/** 计算字符串的 SHA-1 十六进制摘要。 */
async function sha1Hex(input: string): Promise<string> {
  const encoder = new TextEncoder();
  const data = encoder.encode(input);
  const hashBuffer = await crypto.subtle.digest("SHA-1", data);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map((b) => b.toString(16).padStart(2, "0")).join("");
}

/**
 * 把旧版 `<rootDir>/.runtime/workspaces/<id>.json` 迁移到平台缓存目录，并在目录清空后清理旧路径。
 *
 * @param rootDir 旧版工作区根目录。
 * @param workspaceId 数据目录哈希得到的工作区 id。
 * @param targetPath 迁移后的目标文件路径。
 */
async function migrateOldWorkspace(
  rootDir: string,
  workspaceId: string,
  targetPath: string,
): Promise<void> {
  const oldPath = join(
    rootDir,
    ".runtime",
    "workspaces",
    `${workspaceId}.json`,
  );
  try {
    const raw = await Deno.readTextFile(oldPath);
    await Deno.mkdir(getWorkspaceDir(), { recursive: true });
    await Deno.writeTextFile(targetPath, raw);
    await Deno.remove(oldPath);
    try {
      // clean up empty old directories
      const oldWsDir = join(rootDir, ".runtime", "workspaces");
      const entries: string[] = [];
      for await (const _entry of Deno.readDir(oldWsDir)) {
        entries.push("");
      }
      if (entries.length === 0) {
        try {
          await Deno.remove(oldWsDir);
        } catch {
          // ignore
        }
        try {
          await Deno.remove(join(rootDir, ".runtime"));
        } catch {
          // ignore
        }
      }
    } catch {
      // old dirs don't exist, nothing to clean
    }
  } catch {
    // old file doesn't exist, nothing to migrate
  }
}

/**
 * 创建工作区存储：以数据目录绝对路径的 SHA-1 前 12 位作为文件名，隔离不同数据目录的快照。
 *
 * @param rootDir 旧版 `.runtime/` 工作区所在根目录，仅用于迁移。
 * @param dataDir 数据目录绝对路径，决定工作区文件名。
 * @returns `workspacePath` 为快照文件路径；`load` 读取并校验快照（不存在时尝试迁移，仍无则返回
 * `null`）；`save` 校验并写回快照，返回补齐默认值后的对象。
 */
export async function createWorkspaceStore(rootDir: string, dataDir: string) {
  const stateDir = getWorkspaceDir();
  const workspaceId = (await sha1Hex(dataDir)).slice(0, 12);
  const workspacePath = join(stateDir, `${workspaceId}.json`);

  /** 读取并校验工作区快照；文件缺失时先尝试从旧位置迁移。 */
  async function load(): Promise<WorkspaceSnapshot | null> {
    try {
      const raw = await Deno.readTextFile(workspacePath);
      return workspaceSnapshotSchema.parse(JSON.parse(raw));
    } catch (error) {
      if (isMissingFile(error)) {
        // try old location
        await migrateOldWorkspace(rootDir, workspaceId, workspacePath);
        try {
          const raw = await Deno.readTextFile(workspacePath);
          return workspaceSnapshotSchema.parse(JSON.parse(raw));
        } catch {
          return null;
        }
      }
      throw error;
    }
  }

  /** 校验请求体并写入快照文件（JSON，缩进 2 格）。 */
  async function save(snapshot: unknown): Promise<WorkspaceSnapshot> {
    const parsed = workspaceSnapshotSchema.parse(snapshot);
    await Deno.mkdir(stateDir, { recursive: true });
    await Deno.writeTextFile(
      workspacePath,
      `${JSON.stringify(parsed, null, 2)}\n`,
    );
    return parsed;
  }

  return {
    workspacePath,
    load,
    save,
  };
}

function isMissingFile(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    "code" in error &&
    (error as Record<string, unknown>).code === "ENOENT"
  );
}

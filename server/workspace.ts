import { join } from "@std/path";
import { z } from "zod";
import { getWorkspaceDir } from "./cache.ts";
import type { WorkspaceSnapshot } from "../src/types/index.ts";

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
  maxPoints: z.number().default(1600),
});

async function sha1Hex(input: string): Promise<string> {
  const encoder = new TextEncoder();
  const data = encoder.encode(input);
  const hashBuffer = await crypto.subtle.digest("SHA-1", data);
  const hashArray = Array.from(new Uint8Array(hashBuffer));
  return hashArray.map((b) => b.toString(16).padStart(2, "0")).join("");
}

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

export async function createWorkspaceStore(rootDir: string, dataDir: string) {
  const stateDir = getWorkspaceDir();
  const workspaceId = (await sha1Hex(dataDir)).slice(0, 12);
  const workspacePath = join(stateDir, `${workspaceId}.json`);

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

import { join } from "@std/path";
import { z } from "zod";
import { getWorkspaceDir } from "./cache.ts";

const workspaceSnapshotSchema = z.object({
  theme: z.enum(["dark", "light"]).optional(),
  leftPanelOpen: z.boolean().default(true),
  rightPanelOpen: z.boolean().default(true),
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
  const oldPath = join(rootDir, ".runtime", "workspaces", `${workspaceId}.json`);
  try {
    const raw = await Deno.readTextFile(oldPath);
    await Deno.mkdir(getWorkspaceDir(), { recursive: true });
    await Deno.writeTextFile(targetPath, raw);
    await Deno.remove(oldPath);
    try {
      const oldWsDir = join(rootDir, ".runtime", "workspaces");
      const entries: string[] = [];
      for await (const _entry of Deno.readDir(oldWsDir)) {
        entries.push("");
      }
      if (entries.length === 0) {
        try {
          await Deno.remove(oldWsDir);
        } catch { /* ignore */ }
        try {
          await Deno.remove(join(rootDir, ".runtime"));
        } catch { /* ignore */ }
      }
    } catch { /* old dirs don't exist */ }
  } catch { /* old file doesn't exist */ }
}

export async function createWorkspaceStore(rootDir: string, dataDir: string) {
  const stateDir = getWorkspaceDir();
  const workspaceId = (await sha1Hex(dataDir)).slice(0, 12);
  const workspacePath = join(stateDir, `${workspaceId}.json`);

  async function load(): Promise<z.infer<typeof workspaceSnapshotSchema> | null> {
    try {
      const raw = await Deno.readTextFile(workspacePath);
      return workspaceSnapshotSchema.parse(JSON.parse(raw));
    } catch (error) {
      if (isMissingFile(error)) {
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

  async function save(snapshot: unknown) {
    const parsed = workspaceSnapshotSchema.parse(snapshot);
    await Deno.mkdir(stateDir, { recursive: true });
    await Deno.writeTextFile(workspacePath, `${JSON.stringify(parsed, null, 2)}\n`);
    return parsed;
  }

  return { workspacePath, load, save };
}

function isMissingFile(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    "code" in error &&
    (error as Record<string, unknown>).code === "ENOENT"
  );
}

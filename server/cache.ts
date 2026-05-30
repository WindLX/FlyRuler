import { join } from "@std/path";

function platformCacheDir(): string {
  const home =
    Deno.env.get("HOME") ||
    Deno.env.get("USERPROFILE") ||
    Deno.env.get("HOMEDRIVE") + (Deno.env.get("HOMEPATH") || "");

  switch (Deno.build.os) {
    case "darwin":
      return join(home, "Library", "Caches", "fr-graph");
    case "windows":
      return join(
        Deno.env.get("LOCALAPPDATA") || join(home, "AppData", "Local"),
        "fr-graph",
        "Cache",
      );
    default: {
      const xdgCache = Deno.env.get("XDG_CACHE_HOME");
      return xdgCache ? join(xdgCache, "fr-graph") : join(home, ".cache", "fr-graph");
    }
  }
}

let _cacheDir: string | null = null;

export function getCacheDir(): string {
  if (_cacheDir === null) {
    _cacheDir = platformCacheDir();
  }
  return _cacheDir;
}

export function getWorkspaceDir(): string {
  return join(getCacheDir(), "workspaces");
}

export async function clearCache(dir?: string): Promise<{ path: string; removed: number }> {
  const cacheDir = dir ?? getCacheDir();
  let removed = 0;

  try {
    const entries: string[] = [];
    for await (const entry of Deno.readDir(cacheDir)) {
      entries.push(join(cacheDir, entry.name));
      removed++;
    }
    for (const entry of entries) {
      await Deno.remove(entry, { recursive: true });
    }
  } catch (error) {
    if (!isMissingFile(error)) throw error;
  }

  return { path: cacheDir, removed };
}

function isMissingFile(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    "code" in error &&
    (error as Record<string, unknown>).code === "ENOENT"
  );
}

/**
 * 平台缓存目录解析：给出 `fr-plot` 存放工作区快照的缓存根，并提供读目录与清理能力。
 */
import { join } from "@std/path";

/**
 * 按操作系统推导缓存目录：macOS 为 `~/Library/Caches/fr-plot`，
 * Windows 为 `%LOCALAPPDATA%/fr-plot/Cache`，Linux 优先 `$XDG_CACHE_HOME/fr-plot`，
 * 否则退回 `~/.cache/fr-plot`。
 */
function platformCacheDir(): string {
  const home = Deno.env.get("HOME") ||
    Deno.env.get("USERPROFILE") ||
    Deno.env.get("HOMEDRIVE") + (Deno.env.get("HOMEPATH") || "");

  switch (Deno.build.os) {
    case "darwin":
      return join(home, "Library", "Caches", "fr-plot");
    case "windows":
      return join(
        Deno.env.get("LOCALAPPDATA") || join(home, "AppData", "Local"),
        "fr-plot",
        "Cache",
      );
    default: {
      // XDG cache home on Linux
      const xdgCache = Deno.env.get("XDG_CACHE_HOME");
      return xdgCache
        ? join(xdgCache, "fr-plot")
        : join(home, ".cache", "fr-plot");
    }
  }
}

/** 进程内缓存的解析结果，避免重复读环境变量。 */
let _cacheDir: string | null = null;

/**
 * 返回当前平台的缓存根目录（首次调用后缓存结果）。
 */
export function getCacheDir(): string {
  if (_cacheDir === null) {
    _cacheDir = platformCacheDir();
  }
  return _cacheDir;
}

/**
 * 返回工作区快照目录，即缓存根下的 `workspaces/`。
 */
export function getWorkspaceDir(): string {
  return join(getCacheDir(), "workspaces");
}

/**
 * 清空缓存目录下的全部条目。
 *
 * @param dir 要清理的目录，默认 `getCacheDir()`；目录不存在时按 0 个条目处理。
 * @returns `path` 为实际清理的目录，`removed` 为删除的顶层条目数。
 */
export async function clearCache(
  dir?: string,
): Promise<{ path: string; removed: number }> {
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

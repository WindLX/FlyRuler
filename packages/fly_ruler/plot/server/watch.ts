/** Recursive changes are coalesced by source path, including metadata-only updates. */
import { relative } from "@std/path";
export function changedSources(dataDir: string, paths: string[]): string[] {
  return [
    ...new Set(paths.flatMap((path) => {
      const name = relative(dataDir, path).replaceAll("\\", "/");
      if (name.endsWith(".parquet")) return [name];
      if (name.endsWith("_metadata.json")) {
        return [name.slice(0, -14) + ".parquet"];
      }
      return [];
    })),
  ];
}
export function watchCatalog(
  dataDir: string,
  broadcast: (event: { type: "catalogChanged"; sources: string[] }) => void,
) {
  const watcher = Deno.watchFs(dataDir, { recursive: true });
  const pending = new Set<string>();
  let timer: ReturnType<typeof setTimeout> | undefined;
  let closed = false;
  let rescan = false;
  const task = (async () => {
    try {
      for await (const event of watcher) {
        const sources = changedSources(dataDir, event.paths);
        for (const source of sources) pending.add(source);
        // Directory creation/removal can represent a whole subtree on some platforms.
        if (!sources.length) rescan = true;
        if (!pending.size && !rescan) continue;
        clearTimeout(timer);
        timer = setTimeout(() => {
          broadcast({
            type: "catalogChanged",
            sources: rescan ? [] : [...pending],
          });
          pending.clear();
          rescan = false;
        }, 300);
      }
    } catch (error) {
      if (!closed) throw error;
    }
  })();
  return {
    async close() {
      closed = true;
      clearTimeout(timer);
      watcher.close();
      await task;
    },
  };
}

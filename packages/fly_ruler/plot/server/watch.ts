/**
 * 数据目录监听：把 `.parquet` 与 `_metadata.json` 的文件变化合并为按数据源去重的
 * `catalogChanged` 事件，供 SSE 广播使用。
 *
 * 递归变化按数据源路径合并，仅 metadata 变化也视为对应数据源变化。
 */
import { relative } from "@std/path";

/** 数据目录尚未创建时的重试间隔（毫秒）。 */
const WATCH_RETRY_MS = 2000;

/**
 * 把文件系统事件路径映射为受影响的数据源文件名。
 *
 * @param dataDir 数据目录绝对路径，用于计算相对路径。
 * @param paths `Deno.watchFs` 事件中的绝对路径列表。
 * @returns 去重后的数据源文件名，非数据源文件被忽略。
 */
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

/**
 * 监听数据目录并把合并后的事件交给回调。
 *
 * 目录尚未创建时不抛错，而是按 {@link WATCH_RETRY_MS} 轮询等待目录出现，因此服务
 * 可以先于数据目录启动；`close()` 会停止重试并等待监听任务结束。
 *
 * @param dataDir 数据目录绝对路径。
 * @param broadcast 事件回调，`sources` 为空数组表示需要整目录重新扫描。
 * @returns 带 `close()` 的监听句柄，用于优雅退出。
 */
export function watchCatalog(
  dataDir: string,
  broadcast: (event: { type: "catalogChanged"; sources: string[] }) => void,
): { close(): Promise<void> } {
  const pending = new Set<string>();
  let timer: ReturnType<typeof setTimeout> | undefined;
  let retry: ReturnType<typeof setTimeout> | undefined;
  let watcher: Deno.FsWatcher | undefined;
  let task: Promise<void> | undefined;
  let closed = false;
  let rescan = false;
  let delayed = false;

  /** 消费监听事件流，延迟 300 毫秒发布以吸收同一批写入。 */
  const consumeEvents = async (active: Deno.FsWatcher) => {
    try {
      for await (const event of active) {
        const sources = changedSources(dataDir, event.paths);
        for (const source of sources) pending.add(source);
        // 目录创建或删除在某些平台上只表现为子树变化，需要整目录重扫。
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
  };

  /** 建立监听；目录缺失时保持重试，其他错误直接抛出。 */
  const start = () => {
    if (closed) return;
    let active: Deno.FsWatcher;
    try {
      active = Deno.watchFs(dataDir, { recursive: true });
    } catch (error) {
      if (error instanceof Deno.errors.NotFound) {
        delayed = true;
        retry = setTimeout(start, WATCH_RETRY_MS);
        return;
      }
      throw error;
    }
    watcher = active;
    task = consumeEvents(active);
    // 监听在目录出现后才建立，此前的文件不会产生事件，需要让客户端整目录重扫。
    if (delayed) broadcast({ type: "catalogChanged", sources: [] });
  };

  start();

  return {
    async close() {
      closed = true;
      clearTimeout(timer);
      clearTimeout(retry);
      watcher?.close();
      await task;
    },
  };
}

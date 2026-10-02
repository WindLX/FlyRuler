/**
 * 校验 Mermaid 图在构建产物里的渲染完整度。
 *
 * 职责：防止标签裁切回归。历史缺陷是 VitePress 的正文行高（28px）会渗进
 * `<foreignObject>` 里的标签 `<p>`，而 Mermaid 按 1.5 倍行高测量节点尺寸，导致标签
 * 最后一行被节点边框裁掉；主题已用 CSS 抵消，本脚本用无头 Chromium 逐个带图页面
 * 测量每个 `foreignObject` 与其内部 `<p>` 的高度，`<p>` 高出容器 1px 以上即判遮挡。
 *
 * 用法：`deno task test-diagrams`（需要先执行 `just _build`）；环境变量
 * `FLYRULER_CHROMIUM` 可指定浏览器可执行文件。
 * 退出码：渲染失败或标签遮挡时汇总失败页抛出错误，退出码 1；产物里没有带图页面或
 * 本机找不到浏览器时按环境缺失处理，退出码 2，避免在缺浏览器的机器上静默通过。
 */

import { walk } from "@std/fs/walk";
import { extname, join, resolve } from "@std/path";

/** 文档站根目录，即本脚本所在 `scripts/` 的上一级。 */
const docsRoot = resolve(import.meta.dirname!, "..");
/** VitePress 构建产物目录，临时本地 HTTP 服务从这里读文件。 */
const distRoot = join(docsRoot, ".vitepress/dist");

/** 运行环境不满足校验前提时的退出码，与「校验失败」的 1 区分。 */
const ENVIRONMENT_EXIT_CODE = 2;

/** 缺少构建产物或浏览器等前提条件；由入口转成退出码 2。 */
class EnvironmentError extends Error {}

/** 本地静态服务的扩展名 → `content-type` 映射，未命中的按二进制流返回。 */
const contentTypes: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".json": "application/json",
  ".woff2": "font/woff2",
  ".png": "image/png",
  ".ico": "image/x-icon",
};

/**
 * 按优先级收集可用的 Chromium 可执行文件。
 *
 * 顺序为 `FLYRULER_CHROMIUM`、Playwright 缓存里的 `chromium-1228` 与 headless
 * shell、系统安装的 `/usr/bin/chromium` 与 `/usr/bin/google-chrome`。
 *
 * @returns 实际存在且为普通文件的候选路径，第一个用于启动；都不存在时为空数组。
 */
async function chromiumCandidates(): Promise<string[]> {
  const home = Deno.env.get("HOME") ?? "";
  const configured = Deno.env.get("FLYRULER_CHROMIUM");
  const candidates = [
    configured,
    join(home, ".cache/ms-playwright/chromium-1228/chrome-linux64/chrome"),
    join(
      home,
      ".cache/ms-playwright/chromium_headless_shell-1228/chrome-headless-shell-linux64/chrome-headless-shell",
    ),
    "/usr/bin/chromium",
    "/usr/bin/google-chrome",
  ];
  const found: string[] = [];
  for (const candidate of candidates) {
    if (!candidate) continue;
    try {
      if ((await Deno.stat(candidate)).isFile) found.push(candidate);
    } catch (error) {
      // 候选路径不存在是正常情况；权限等其他错误要暴露出来。
      if (!(error instanceof Deno.errors.NotFound)) throw error;
    }
  }
  return found;
}

/**
 * 扫描 `dist/` 下所有 HTML，挑出含 `flyruler-mermaid` 标记的带图页面。
 *
 * @returns 相对 `dist/` 的页面路径，按字典序排序；没有带图页面时为空数组。
 */
async function pagesWithDiagrams(): Promise<string[]> {
  const pages: string[] = [];
  for await (
    const entry of walk(distRoot, {
      includeDirs: false,
      exts: [".html"],
    })
  ) {
    const html = await Deno.readTextFile(entry.path);
    if (html.includes("flyruler-mermaid")) {
      pages.push(
        entry.path
          .slice(distRoot.length + 1)
          .split("\\")
          .join("/"),
      );
    }
  }
  return pages.sort();
}

/**
 * 极简 CDP（Chrome DevTools Protocol）客户端。
 *
 * 一条 WebSocket 承载请求与响应，按自增 `id` 把浏览器的回包回填给对应的 Promise。
 */
class Cdp {
  /** 与浏览器 DevTools 端点建立的 WebSocket 连接。 */
  #socket: WebSocket;
  /** 下一条请求的 id。 */
  #nextId = 1;
  /** 未完成的请求：id → 对应的 `resolve` / `reject`。 */
  #pending = new Map<
    number,
    { resolve: (value: unknown) => void; reject: (error: Error) => void }
  >();

  /** 只允许经 `Cdp.connect` 构造，保证进来时握手已完成。 */
  private constructor(socket: WebSocket) {
    this.#socket = socket;
    socket.onmessage = (event) => {
      const message = JSON.parse(event.data as string) as {
        id?: number;
        result?: unknown;
        error?: { message: string };
      };
      if (message.id === undefined) return;
      const pending = this.#pending.get(message.id);
      if (!pending) return;
      this.#pending.delete(message.id);
      if (message.error) pending.reject(new Error(message.error.message));
      else pending.resolve(message.result);
    };
  }

  /**
   * 连接 DevTools 的 WebSocket 端点。
   *
   * @param url 浏览器 stderr 里 `DevTools listening on` 给出的 `ws://…` 地址。
   * @returns 握手完成的客户端实例。
   * @throws 连接失败时抛错，提示无法连接该地址。
   */
  static async connect(url: string): Promise<Cdp> {
    const socket = new WebSocket(url);
    await new Promise<void>((resolveOpen, rejectOpen) => {
      socket.onopen = () => resolveOpen();
      socket.onerror = () => rejectOpen(new Error(`无法连接 ${url}`));
    });
    return new Cdp(socket);
  }

  /**
   * 发送一条 CDP 命令并等待其响应。
   *
   * @param method CDP 方法名，如 `Target.createTarget`、`Page.navigate`。
   * @param params 方法参数，默认空对象。
   * @param sessionId 目标会话 id；不传则发给浏览器级端点。
   * @returns 响应的 `result` 字段。
   * @throws 浏览器返回 `error` 时以该错误信息 reject。
   */
  send(
    method: string,
    params: Record<string, unknown> = {},
    sessionId?: string,
  ): Promise<unknown> {
    const id = this.#nextId++;
    const payload: Record<string, unknown> = { id, method, params };
    if (sessionId) payload.sessionId = sessionId;
    return new Promise((resolveSend, rejectSend) => {
      this.#pending.set(id, { resolve: resolveSend, reject: rejectSend });
      this.#socket.send(JSON.stringify(payload));
    });
  }

  /** 关闭底层 WebSocket；此后不再接受新的测量请求。 */
  close(): void {
    this.#socket.close();
  }
}

/**
 * 注入页面执行的测量脚本。
 *
 * 先等 `.flyruler-mermaid svg` 出现（最多 20s）；若页面回退成
 * `.flyruler-mermaid-source` 源码块或超时，则返回 `error`。成功后量出每个
 * `foreignObject` 与其内 `<p>` 的取整高度。
 *
 * @returns `{ error }` 表示渲染失败或超时；成功时给出图数量与各标签的
 * `{ container, label, text }`，高度单位为 px。
 */
const MEASURE = `(async () => {
  const deadline = Date.now() + 20000;
  while (document.querySelectorAll(".flyruler-mermaid svg").length === 0) {
    if (document.querySelectorAll(".flyruler-mermaid-source").length > 0) {
      return { error: "Mermaid 渲染失败，页面回退了源码块" };
    }
    if (Date.now() > deadline) return { error: "等待 Mermaid 渲染超时" };
    await new Promise((resolve) => setTimeout(resolve, 150));
  }
  const labels = [...document.querySelectorAll(".flyruler-mermaid foreignObject")].map((node) => {
    const paragraph = node.querySelector("p");
    return {
      container: Math.round(node.getBoundingClientRect().height),
      label: paragraph ? Math.round(paragraph.getBoundingClientRect().height) : 0,
      text: (paragraph?.textContent ?? "").trim().slice(0, 24),
    };
  });
  return { diagrams: document.querySelectorAll(".flyruler-mermaid svg").length, labels };
})()`;

/**
 * 删除 Chromium 临时 profile 目录。
 *
 * 浏览器主进程退出后，Crashpad、缓存等子进程可能仍在瞬时写 profile，递归删除
 * 会撞上 `ENOTEMPTY`（`Directory not empty (os error 39)`）而让图表检查误报失败。
 * 这里对 `ENOTEMPTY`/`EBUSY` 退避重试几次；仍然失败时只警告——临时目录残留
 * 不影响图表结论，也不该把 CI 判成红。
 */
async function removeProfile(profile: string): Promise<void> {
  for (let attempt = 0;; attempt++) {
    try {
      await Deno.remove(profile, { recursive: true });
      return;
    } catch (error) {
      if (error instanceof Deno.errors.NotFound) return;
      const code = (error as { code?: string }).code;
      if (code !== "ENOTEMPTY" && code !== "EBUSY") throw error;
      if (attempt >= 4) {
        console.warn(`warning: 无法清理临时目录 ${profile}（${code}），已忽略`);
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 200 * (attempt + 1)));
    }
  }
}

/**
 * 收尾：关闭 CDP 连接、结束浏览器进程、删除临时 profile、关掉静态服务。
 *
 * 进程已退出或临时目录已被清理属于正常情况；其他错误交给调用方暴露。
 */
async function cleanup(
  cdp: Cdp | undefined,
  browser: Deno.ChildProcess,
  profile: string,
  server: Deno.HttpServer<Deno.NetAddr>,
): Promise<void> {
  cdp?.close();
  try {
    await browser.kill();
  } catch (error) {
    if (!(error instanceof Deno.errors.NotFound)) throw error;
  }
  await browser.status;
  await removeProfile(profile);
  await server.shutdown();
}

/**
 * 主流程：列出带图页面 → 收集浏览器候选 → 起本地静态服务 → 启动无头 Chromium →
 * 逐页用 CDP 测量标签高度 → 汇总渲染失败与遮挡。
 *
 * 没有带图页面或找不到浏览器时抛 `EnvironmentError`（退出码 2）；有失败时抛错
 * （退出码 1）。
 */
async function main(): Promise<void> {
  const pages = await pagesWithDiagrams();
  if (!pages.length) {
    throw new EnvironmentError(
      `在 ${distRoot} 下找不到带 Mermaid 图的页面，请先执行 just _build。`,
    );
  }
  const browsers = await chromiumCandidates();
  if (!browsers.length) {
    throw new EnvironmentError(
      `找不到 Chromium，无法校验 ${pages.length} 个带图页面；` +
        "请安装浏览器、设置 FLYRULER_CHROMIUM，或改用不含图示门禁的 just check。",
    );
  }

  // 产物用临时静态服务挂在回环地址上，端口交给系统分配。
  const server = Deno.serve(
    {
      hostname: "127.0.0.1",
      port: 0,
      onListen: () => {},
    },
    async (request) => {
      const url = new URL(request.url);
      let path = decodeURIComponent(url.pathname);
      if (path.endsWith("/")) path += "index.html";
      const candidates = extname(path)
        ? [path]
        : [`${path}.html`, `${path}/index.html`];
      for (const candidate of candidates) {
        try {
          const body = await Deno.readFile(join(distRoot, candidate));
          return new Response(body, {
            headers: {
              "content-type": contentTypes[extname(candidate)] ??
                "application/octet-stream",
            },
          });
        } catch (error) {
          // 候选路径不存在就试下一个；其他读取错误直接暴露。
          if (!(error instanceof Deno.errors.NotFound)) throw error;
        }
      }
      return new Response("not found", { status: 404 });
    },
  );
  const origin = `http://127.0.0.1:${server.addr.port}`;

  // 独立临时 profile，避免污染用户浏览器状态；remote-debugging-port=0 由系统选端口。
  const profile = await Deno.makeTempDir({ prefix: "flyruler-diagrams-" });
  const process = new Deno.Command(browsers[0], {
    args: [
      "--headless=new",
      "--no-sandbox",
      "--disable-gpu",
      "--disable-dev-shm-usage",
      "--hide-scrollbars",
      "--window-size=1280,900",
      "--remote-debugging-port=0",
      `--user-data-dir=${profile}`,
      "about:blank",
    ],
    stdout: "piped",
    stderr: "piped",
  }).spawn();

  const failures: string[] = [];
  let cdp: Cdp | undefined;
  let cleanupError: unknown;
  // 从 stderr 里读 DevTools 端点；Chromium 未输出即视为启动失败。
  try {
    const reader = process.stderr.getReader();
    const decoder = new TextDecoder();
    let endpoint = "";
    while (!endpoint) {
      const { value, done } = await reader.read();
      if (done) break;
      const match = decoder
        .decode(value)
        .match(/DevTools listening on (ws:\/\/\S+)/);
      if (match) endpoint = match[1];
    }
    reader.releaseLock();
    if (!endpoint) throw new Error("Chromium 未输出 DevTools 端点");

    cdp = await Cdp.connect(endpoint);
    // 每个页面单独开 target，测量完立即关闭，避免页面之间互相干扰。
    for (const page of pages) {
      const { targetId } = (await cdp.send("Target.createTarget", {
        url: "about:blank",
      })) as {
        targetId: string;
      };
      const { sessionId } = (await cdp.send("Target.attachToTarget", {
        targetId,
        flatten: true,
      })) as { sessionId: string };
      try {
        await cdp.send("Page.enable", {}, sessionId);
        const loaded = new Promise<void>((resolveLoad) => {
          const timer = setTimeout(resolveLoad, 20000);
          void cdp!
            .send("Page.navigate", { url: `${origin}/${page}` }, sessionId)
            .then(() => {
              clearTimeout(timer);
              resolveLoad();
            });
        });
        await loaded;
        const result = (await cdp.send(
          "Runtime.evaluate",
          { expression: MEASURE, awaitPromise: true, returnByValue: true },
          sessionId,
        )) as {
          result: {
            value: {
              error?: string;
              diagrams?: number;
              labels?: { container: number; label: number; text: string }[];
            };
          };
        };
        const value = result.result.value;
        if (value.error) {
          failures.push(`${page} -> ${value.error}`);
          continue;
        }
        let clipped = 0;
        // 标签比容器高出 1px 以上才算遮挡，容忍取整误差。
        for (const label of value.labels ?? []) {
          if (label.label > label.container + 1) {
            clipped += 1;
            failures.push(
              `${page} -> 标签被遮挡：「${label.text}」高 ${label.label}px，容器 ${label.container}px`,
            );
          }
        }
        console.log(
          `${page}: ${value.diagrams} 张图、${
            (value.labels ?? []).length - clipped
          } 个标签正常` +
            (clipped ? `、${clipped} 个被遮挡` : ""),
        );
      } finally {
        await cdp.send("Target.closeTarget", { targetId });
      }
    }
  } finally {
    // 清理阶段不能抛错盖掉校验结果，先记下来，等结论文本算完再抛。
    try {
      await cleanup(cdp, process, profile, server);
    } catch (error) {
      cleanupError = error;
    }
  }

  if (cleanupError) throw cleanupError;
  // 有失败就整体抛出（退出码 1）；全部通过时打印统计并退出 0。
  if (failures.length) throw new Error(failures.join("\n"));
  console.log(
    `Checked ${pages.length} pages with diagrams: no clipped labels.`,
  );
}

try {
  await main();
} catch (error) {
  if (error instanceof EnvironmentError) {
    console.error(`[环境缺失] ${error.message}`);
    Deno.exit(ENVIRONMENT_EXIT_CODE);
  }
  throw error;
}

/**
 * 外部 Deno 脚本执行器：在独立子进程里先类型检查、再运行本地 TS 视图脚本。
 *
 * 约定（与前端 `src/api/client.ts` 的 `runScript` 对齐）：
 * - 子进程「完成」即返回 200 风格的结构化结果，**非零退出与被超时 kill 都不抛错**；
 * - `stdout`/`stderr` 各截断到 4096 字节；
 * - 只有请求级问题（脚本不存在、外部 Deno 不可用）才抛带 `statusCode` 的错误。
 *
 * 权限白名单保持最小：只读脚本目录、数据目录与临时目录，只写临时目录下的
 * `result.json`；临时目录在 `finally` 中清理。
 */
import {
  dirname,
  extname,
  isAbsolute,
  join,
  resolve,
  toFileUrl,
} from "@std/path";
import type { PlotContext } from "../src/types/index.ts";
import { resolveView } from "./view.ts";
import { createHttpError, type ScriptRunResult } from "./schema.ts";

/** `stdout`/`stderr` 的截断上限（字节）。 */
const OUTPUT_LIMIT_BYTES = 4096;

/** Resolve Deno's parsed local module graph without scanning neighboring files. */
export async function discoverLocalScriptModules(
  entryPath: string,
): Promise<string[]> {
  const entry = resolve(entryPath);
  let command: Deno.Command;
  try {
    command = new Deno.Command("deno", {
      args: [
        "info",
        "--json",
        "--no-config",
        "--no-lock",
        "--no-remote",
        "--no-npm",
        entry,
      ],
      stdout: "piped",
      stderr: "piped",
    });
  } catch (error) {
    throw toDenoUnavailableError(error);
  }
  let result: Deno.CommandOutput;
  try {
    result = await command.output();
  } catch (error) {
    throw toDenoUnavailableError(error);
  }
  if (result.code !== 0) {
    throw new Error(
      `Could not resolve local script imports for ${entry}: ${
        new TextDecoder().decode(result.stderr).trim()
      }`,
    );
  }
  const graph: unknown = JSON.parse(new TextDecoder().decode(result.stdout));
  if (
    typeof graph !== "object" || graph === null || !("modules" in graph) ||
    !Array.isArray(graph.modules)
  ) {
    throw new Error(`Deno returned an invalid module graph for ${entry}`);
  }
  const modules = new Set<string>([entry]);
  for (const module of graph.modules) {
    if (
      typeof module !== "object" || module === null || !("local" in module) ||
      typeof module.local !== "string"
    ) continue;
    const path = resolve(module.local);
    if (
      !isAbsolute(path) ||
      path.split(/[\\/]/).some((part) =>
        ["node_modules", ".git", ".venv", "__pycache__"].includes(part)
      ) ||
      ![".ts", ".mts", ".tsx"].includes(extname(path))
    ) continue;
    const info = await Deno.lstat(path);
    if (!info.isFile || info.isSymlink) continue;
    modules.add(path);
  }
  return [...modules];
}

/** 脚本执行的默认超时（毫秒）；CLI 可用 `--script-timeout` 覆盖。 */
export const DEFAULT_SCRIPT_TIMEOUT_MS = 60_000;

/** 单次子进程执行的结果。 */
type DenoRunOutcome = {
  /** 已截断并解码的 stdout。 */
  stdout: string;
  /** 已截断并解码的 stderr。 */
  stderr: string;
  /** 退出码；被 kill 时是信号终止后的退出码。 */
  exitCode: number;
  /** 是否因超时被强制结束。 */
  timedOut: boolean;
};

/**
 * 把子进程输出的原始字节截断到 4096 字节并解码为 UTF-8 文本。
 *
 * 按字节而非字符截断，保证契约里的 4096 是真实传输上限；截断处若落在多字节
 * 序列中间，非致命解码器会给出替换字符而不会抛错。
 *
 * @param bytes 子进程输出字节。
 * @returns 至多 4096 字节对应的文本。
 */
function decodeTruncated(bytes: Uint8Array): string {
  const slice = bytes.byteLength > OUTPUT_LIMIT_BYTES
    ? bytes.subarray(0, OUTPUT_LIMIT_BYTES)
    : bytes;
  return new TextDecoder().decode(slice);
}

/**
 * 运行一个 Deno 子进程，并在超时后强制结束它。
 *
 * @param args 传给 `deno` 的参数（不含可执行文件名）。
 * @param timeoutMs 超时毫秒数，超时后发送 `SIGKILL`。
 * @returns 截断后的输出、退出码与超时标记。
 * @throws 当外部 Deno 不存在时抛 400，提示安装并加入 `PATH`。
 */
async function runDeno(
  args: string[],
  timeoutMs: number,
): Promise<DenoRunOutcome> {
  let child: Deno.ChildProcess;
  try {
    child = new Deno.Command("deno", {
      args,
      stdout: "piped",
      stderr: "piped",
    }).spawn();
  } catch (error: unknown) {
    throw toDenoUnavailableError(error);
  }

  // 超时后 kill 子进程；`output()` 会随进程退出而 resolve，交由下面统一收尾。
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    try {
      child.kill("SIGKILL");
    } catch {
      // 进程可能刚好自行退出，kill 失败无需处理。
    }
  }, timeoutMs);

  try {
    const output = await child.output();
    return {
      stdout: decodeTruncated(output.stdout),
      stderr: decodeTruncated(output.stderr),
      exitCode: output.code,
      timedOut,
    };
  } catch (error: unknown) {
    // 进程启动失败（例如 deno 不在 PATH）会在 output() 阶段以 NotFound 暴露。
    throw toDenoUnavailableError(error);
  } finally {
    clearTimeout(timer);
  }
}

/**
 * 把「外部 Deno 不可用」类错误规范化为 400 响应。
 *
 * @param error 捕获到的异常。
 * @returns 原样返回非 NotFound 错误；NotFound 时返回 400 错误。
 */
function toDenoUnavailableError(error: unknown): unknown {
  if (error instanceof Deno.errors.NotFound) {
    return createHttpError(
      400,
      "External Deno is required for TS scripts. Install Deno and ensure it is on PATH.",
    );
  }
  return error;
}

/**
 * 计算自 `startedAt` 起经过的毫秒数。
 *
 * @param startedAt `performance.now()` 记录的起点。
 * @returns 取整后的毫秒数。
 */
function elapsedMs(startedAt: number): number {
  return Math.max(0, Math.round(performance.now() - startedAt));
}

/**
 * 在独立 Deno 子进程中类型检查并执行本地 TS 视图脚本。
 *
 * @param path 脚本的本地路径；不存在时抛 404。
 * @param context 传给脚本的数据上下文（数据目录与各数据源结构）。
 * @param options `timeoutMs` 覆盖默认 60000ms 超时。
 * @returns 结构化执行结果；任一步超时都返回 `timeout: true` 且不带 `result`。
 */
export async function executeScript(
  path: string,
  context: PlotContext,
  options: { timeoutMs?: number } = {},
): Promise<ScriptRunResult> {
  const scriptPath = resolve(path);

  // 请求级校验：脚本必须已存在，避免把 ENOENT 混进「脚本输出」里。
  try {
    const info = await Deno.stat(scriptPath);
    if (!info.isFile) {
      throw createHttpError(404, `Script not found: ${scriptPath}`);
    }
  } catch (error: unknown) {
    if (error instanceof Deno.errors.NotFound) {
      throw createHttpError(404, `Script not found: ${scriptPath}`);
    }
    throw error;
  }

  const timeoutMs = options.timeoutMs ?? DEFAULT_SCRIPT_TIMEOUT_MS;
  const moduleReadPaths = [
    ...new Set(
      (await discoverLocalScriptModules(scriptPath)).map(dirname),
    ),
  ];
  const startedAt = performance.now();
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-script-" });
  try {
    // 第一步：类型检查。脚本自身编译不过属于脚本问题，用 200 + stderr 表达。
    const checked = await runDeno(
      [
        "check",
        "--no-config",
        "--no-lock",
        "--no-remote",
        "--no-npm",
        scriptPath,
      ],
      timeoutMs,
    );
    if (checked.timedOut || checked.exitCode !== 0) {
      return {
        stdout: checked.stdout,
        stderr: checked.stderr,
        exitCode: checked.exitCode,
        durationMs: elapsedMs(startedAt),
        timeout: checked.timedOut,
      };
    }

    // 第二步：在受限权限下运行脚本，脚本把视图写到临时 result.json。
    const resultPath = join(temp, "result.json");
    const contextPath = join(temp, "context.json");
    await Deno.writeTextFile(contextPath, JSON.stringify(context));
    const runner = join(temp, "runner.ts");
    await Deno.writeTextFile(
      runner,
      `import createView from ${
        JSON.stringify(toFileUrl(scriptPath).href)
      };\nif (typeof createView !== 'function') throw new Error('Script must default-export a PlotScript function');\nconst context = JSON.parse(await Deno.readTextFile(${
        JSON.stringify(contextPath)
      }));\nconst view = await createView(context);\nawait Deno.writeTextFile(${
        JSON.stringify(resultPath)
      }, JSON.stringify(view));\n`,
    );

    const output = await runDeno(
      [
        "run",
        "--no-config",
        "--no-lock",
        "--no-remote",
        "--no-npm",
        "--no-prompt",
        `--allow-read=${
          [
            ...moduleReadPaths,
            ...context.roots.map((root) => root.path),
            ...context.sources.map((source) => source.path ?? ""),
            temp,
          ].filter(Boolean).join(",")
        }`,
        `--allow-write=${resultPath}`,
        runner,
      ],
      timeoutMs,
    );
    if (output.timedOut || output.exitCode !== 0) {
      return {
        stdout: output.stdout,
        stderr: output.stderr,
        exitCode: output.exitCode,
        durationMs: elapsedMs(startedAt),
        timeout: output.timedOut,
      };
    }

    // 进程成功退出但没写出合法视图，同样按「脚本失败」表达，便于前端显示 stderr。
    let resolved: { view: unknown; warnings: string[] };
    try {
      resolved = resolveView(
        JSON.parse(await Deno.readTextFile(resultPath)),
        context,
      );
    } catch (error: unknown) {
      return {
        stdout: output.stdout,
        stderr: error instanceof Error ? error.message : String(error),
        exitCode: 1,
        durationMs: elapsedMs(startedAt),
        timeout: false,
      };
    }

    return {
      result: resolved,
      stdout: output.stdout,
      stderr: output.stderr,
      exitCode: 0,
      durationMs: elapsedMs(startedAt),
      timeout: false,
    };
  } finally {
    // 无论成功、失败还是超时，都清理临时目录。
    await Deno.remove(temp, { recursive: true });
  }
}

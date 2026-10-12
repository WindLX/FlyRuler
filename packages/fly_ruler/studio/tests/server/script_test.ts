import { assertEquals, assertExists, assertRejects } from "@std/assert";
import { dirname, join } from "@std/path";
import { createDataAccess } from "../../server/data.ts";
import { collectContext } from "../../server/view.ts";
import {
  DEFAULT_SCRIPT_TIMEOUT_MS,
  executeScript,
} from "../../server/script.ts";
import { sampleView } from "./fixtures.ts";

/**
 * 在临时目录里写一个脚本，返回脚本路径。
 *
 * @param temp 临时目录。
 * @param source 脚本源码。
 * @returns 脚本的绝对路径。
 */
async function writeScript(temp: string, source: string): Promise<string> {
  const path = join(temp, "view.ts");
  await Deno.writeTextFile(path, source);
  return path;
}

Deno.test("script stdout is captured and the view comes back as result", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-script-test-" });
  const parquetPath =
    new URL("./test-data/test_data.parquet", import.meta.url).pathname;
  const data = await createDataAccess(
    dirname(parquetPath),
    new Map([["test_data.parquet", parquetPath]]),
  );
  try {
    const context = await collectContext(data);
    const script = await writeScript(
      temp,
      `console.log('script-marker');\nexport default () => (${
        JSON.stringify(sampleView("test_data.parquet"))
      });`,
    );

    const outcome = await executeScript(script, context, { timeoutMs: 30_000 });

    assertEquals(outcome.timeout, false);
    assertEquals(outcome.exitCode, 0);
    // 子进程的 stdout 随响应返回，方便前端在脚本里打日志。
    assertEquals(outcome.stdout?.includes("script-marker") ?? false, true);
    const view = outcome.result?.view as { runs: unknown[] } | undefined;
    assertExists(view);
    assertEquals(view.runs.length, 1);
  } finally {
    await data.close();
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("runaway script is killed once the timeout elapses", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-script-test-" });
  const parquetPath =
    new URL("./test-data/test_data.parquet", import.meta.url).pathname;
  const data = await createDataAccess(
    dirname(parquetPath),
    new Map([["test_data.parquet", parquetPath]]),
  );
  try {
    const context = await collectContext(data);
    // 挂着一个长定时器的脚本：进程不会自己退出，只能靠超时结束。
    const script = await writeScript(
      temp,
      "console.log('script-started');\n" +
        "export default async () => {\n" +
        "  await new Promise((resolve) => setTimeout(resolve, 60_000));\n" +
        "  return {};\n" +
        "};",
    );

    const startedAt = performance.now();
    const outcome = await executeScript(script, context, { timeoutMs: 2000 });
    const elapsed = performance.now() - startedAt;

    assertEquals(outcome.timeout, true);
    assertEquals(outcome.result, undefined);
    // 超时按实际耗时生效，而不是立刻放弃。
    assertEquals(elapsed >= 1500, true);
    assertEquals(elapsed < 20_000, true);
  } finally {
    await data.close();
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("missing script is a request-level 404", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-script-test-" });
  const parquetPath =
    new URL("./test-data/test_data.parquet", import.meta.url).pathname;
  const data = await createDataAccess(
    dirname(parquetPath),
    new Map([["test_data.parquet", parquetPath]]),
  );
  try {
    const context = await collectContext(data);
    await assertRejects(
      () => executeScript(join(temp, "missing.ts"), context),
      Error,
      "Script not found",
    );
  } finally {
    await data.close();
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("default script timeout is 60 seconds", () => {
  assertEquals(DEFAULT_SCRIPT_TIMEOUT_MS, 60_000);
});

Deno.test("stdout and stderr are truncated to 4096 bytes each", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-script-test-" });
  const parquetPath =
    new URL("./test-data/test_data.parquet", import.meta.url).pathname;
  const data = await createDataAccess(
    dirname(parquetPath),
    new Map([["test_data.parquet", parquetPath]]),
  );
  try {
    const context = await collectContext(data);
    // 各写 5000 字节：超出部分必须被截断，而不是整段塞进 JSON 响应。
    const script = await writeScript(
      temp,
      "const payload = 'x'.repeat(5000);\n" +
        "console.log(payload);\n" +
        "console.error(payload);\n" +
        `export default () => (${
          JSON.stringify(sampleView("test_data.parquet"))
        });`,
    );

    const outcome = await executeScript(script, context, { timeoutMs: 30_000 });

    assertEquals(outcome.exitCode, 0);
    assertEquals(outcome.stdout?.length, 4096);
    assertEquals(outcome.stderr?.length, 4096);
    assertEquals(outcome.stdout, "x".repeat(4096));
  } finally {
    await data.close();
    await Deno.remove(temp, { recursive: true });
  }
});

Deno.test("non-zero exit returns a structured outcome instead of throwing", async () => {
  const temp = await Deno.makeTempDir({ prefix: "fr-plot-script-test-" });
  const parquetPath =
    new URL("./test-data/test_data.parquet", import.meta.url).pathname;
  const data = await createDataAccess(
    dirname(parquetPath),
    new Map([["test_data.parquet", parquetPath]]),
  );
  try {
    const context = await collectContext(data);
    const script = await writeScript(
      temp,
      "throw new Error('boom-from-script');\nexport default () => ({});",
    );

    const outcome = await executeScript(script, context, { timeoutMs: 30_000 });

    // 子进程失败走 200 风格结果体：带 exitCode/stderr，但没有 result。
    assertEquals(outcome.exitCode === 0, false);
    assertEquals(outcome.timeout, false);
    assertEquals(outcome.result, undefined);
    assertEquals(outcome.stderr?.includes("boom-from-script") ?? false, true);
  } finally {
    await data.close();
    await Deno.remove(temp, { recursive: true });
  }
});

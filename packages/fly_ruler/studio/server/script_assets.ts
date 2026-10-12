/** 离线初始化和 HTTP 下载共用嵌入二进制的脚本契约与示例。 */
import { join, resolve } from "@std/path";

/** 读取与当前 fr-studio 一同构建的共享类型声明。 */
export function readScriptTypes(): Promise<string> {
  return Deno.readTextFile(new URL("../src/types/index.ts", import.meta.url));
}

/** 对外示例与源码示例都导入相邻 plot-api.ts。 */
export async function readScriptExample(): Promise<string> {
  return await Deno.readTextFile(
    new URL("../examples/comparison.ts", import.meta.url),
  );
}

/** 初始化脚本目录；不启动服务，不调用外部 Deno，不覆盖任何同名文件。 */
export async function initializeScriptWorkspace(
  directory: string,
): Promise<string> {
  const destination = resolve(directory);
  const files = [
    { name: "plot-api.ts", contents: await readScriptTypes() },
    { name: "comparison.ts", contents: await readScriptExample() },
    {
      name: "deno.json",
      contents: JSON.stringify(
        {
          tasks: {
            check:
              "deno check --no-config --no-lock --no-remote --no-npm comparison.ts",
          },
        },
        null,
        2,
      ) + "\n",
    },
  ];
  for (const file of files) {
    const path = join(destination, file.name);
    try {
      await Deno.lstat(path);
    } catch (error) {
      if (error instanceof Deno.errors.NotFound) continue;
      throw error;
    }
    throw new Error(
      `File already exists: ${path}. Choose another directory; existing scripts are preserved.`,
    );
  }
  await Deno.mkdir(destination, { recursive: true });
  for (const file of files) {
    await Deno.writeTextFile(join(destination, file.name), file.contents, {
      createNew: true,
    });
  }
  return destination;
}

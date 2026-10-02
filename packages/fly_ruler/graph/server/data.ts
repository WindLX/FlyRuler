/**
 * 模块职责：在编译产物目录中发现 schema-v2 系统产物，校验清单与 `system_ir.json`
 * 的 SHA-256 摘要，并把系统 IR 按需交给上层；本模块只读产物，不触发编译也不写入。
 */

import { dirname, join, resolve } from "@std/path";
import type { SystemData } from "./schema.ts";

// 产物类型的唯一事实源在 `server/schema.ts`；这里重新导出，保持既有调用点
// （以及文档中「类型定义在 `server/data.ts`」的说法）继续可用。
export type {
  BlockData,
  ConnectionData,
  JacobianRequest,
  Manifold,
  PortDecl,
  PortIr,
  ResourceMeta,
  SO3Representation,
  SystemData,
} from "./schema.ts";

/** 系统产物清单：指向本层系统 IR，并通过 `dependencies` 指回上游产物。 */
interface SystemManifest {
  /** 产物格式版本，当前只支持 2。 */
  schema_version: 3;
  /** 产物种类，系统产物固定为 `system`。 */
  kind: "system" | "bundle";
  /** 产物键，用于标识同一次编译链路。 */
  key: string;
  /** 编译期元数据，例如模型名与时间戳。 */
  metadata: Record<string, unknown>;
  /** 依赖的其它产物，值为相对本清单目录的路径。 */
  dependencies: Record<string, string>;
  /** 本产物携带的文件，系统 IR 位于 `system_ir`。 */
  files: {
    system_ir: {
      /** 相对本清单目录的 IR 路径。 */
      path: string;
      /** 文件字节数。 */
      size: number;
      /** 文件内容的 SHA-256 摘要，十六进制小写。 */
      checksum: string;
    };
  };
}

/** 遍历依赖链时读到的通用产物清单，可能是 system、plan、backend、native 或 project。 */
interface ArtifactManifest {
  /** 产物格式版本，当前只支持 2。 */
  schema_version: 3;
  /** 产物种类；只有 `system` 会终止依赖遍历。 */
  kind: "system" | "plan" | "program" | "native" | "project" | "bundle";
  /** 产物键。 */
  key: string;
  /** 编译期元数据。 */
  metadata: Record<string, unknown>;
  /** 依赖的其它产物，值为相对本清单目录的路径。 */
  dependencies: Record<string, string>;
  /** 本产物携带的文件，按文件名索引。 */
  files: Record<string, { path: string; size: number; checksum: string }>;
}

/**
 * 打开一份编译产物并建立只读访问：定位最新的 schema-v2 产物、沿依赖链找到系统
 * 产物、校验 `system_ir.json` 摘要，然后返回按需解析的 `getSystem`。
 *
 * @param artifactPath 产物目录、某个 `manifest.json`，或它们的上级构建目录；目录
 *   输入会在整棵子树里按清单 mtime 选择最新的 schema-v2 产物。
 * @returns 选中的产物路径、系统产物根目录、IR 文件路径，以及 `getSystem` 与 `close`。
 * @throws 找不到 schema-v2 产物、schema 版本不受支持、依赖链没有系统产物，
 *   或 IR 摘要与清单不一致时抛出 `Error`。
 */
export async function createSystemAccess(artifactPath: string) {
  const resolvedArtifact = resolve(artifactPath);
  const {
    selectedArtifactPath,
    systemManifestPath: manifestPath,
  } = await findSystemManifest(resolvedArtifact);

  const manifest = JSON.parse(
    await Deno.readTextFile(manifestPath),
  ) as SystemManifest;
  if (
    !(["system", "bundle"].includes(manifest.kind)) ||
    manifest.schema_version !== 3
  ) {
    throw new Error(`Unsupported FlyRuler system artifact: ${manifestPath}`);
  }
  const systemPath = manifest.kind === "bundle"
    ? dirname(manifestPath)
    : dirname(dirname(manifestPath));
  const systemIrPath = resolve(
    dirname(manifestPath),
    manifest.files.system_ir.path,
  );
  const content = await Deno.readTextFile(systemIrPath);
  const digest = await crypto.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(content),
  );
  const checksum = Array.from(new Uint8Array(digest))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
  if (checksum !== manifest.files.system_ir.checksum) {
    throw new Error(`Artifact checksum mismatch: ${systemIrPath}`);
  }

  return {
    // Report the concrete artifact selected from a broad build directory. This
    // makes automatic "latest" selection visible in the health endpoint and
    // CLI instead of silently hiding which cached compilation was opened.
    /** 从宽泛构建目录中实际选中的产物目录，用于健康检查与启动日志。 */
    artifactPath: selectedArtifactPath,
    /** 系统产物根目录，即清单所在目录的上一级。 */
    systemPath,
    /** `system_ir.json` 的绝对路径。 */
    systemIrPath,
    /** 按需把已校验的 IR 原文解析为 `SystemData`。 */
    getSystem: () => JSON.parse(content) as SystemData,
    /** 释放访问句柄；当前是空实现，保留为未来的资源回收点。 */
    async close() {
      // no-op
    },
  };
}

/**
 * 定位系统产物清单：文件输入直接当清单；目录输入先看 `manifest.json` 与
 * `system/manifest.json`，都没有时迭代遍历整棵目录树并按 mtime 选最新的
 * schema-v2 清单；最后沿 `dependencies` 逐级前进到 `kind === "system"`。
 *
 * @param path 已解析为绝对路径的候选产物路径。
 * @returns `selectedArtifactPath`（用户可见的选中产物）与 `systemManifestPath`。
 * @throws 找不到 schema-v2 产物、schema 版本不是 2，或依赖链里没有系统产物时抛出 `Error`。
 */
async function findSystemManifest(path: string): Promise<{
  selectedArtifactPath: string;
  systemManifestPath: string;
}> {
  const stat = await Deno.stat(path);
  let manifestPath: string | undefined;
  let selectedArtifactPath: string;
  if (stat.isFile) {
    manifestPath = path;
    selectedArtifactPath = dirname(path);
  } else {
    try {
      const directManifest = join(path, "manifest.json");
      if ((await Deno.stat(directManifest)).isFile) {
        manifestPath = directManifest;
      }
    } catch (error) {
      if (!(error instanceof Deno.errors.NotFound)) throw error;
    }
    if (manifestPath === undefined) {
      try {
        const systemManifest = join(path, "system", "manifest.json");
        if ((await Deno.stat(systemManifest)).isFile) {
          manifestPath = systemManifest;
        }
      } catch (error) {
        if (!(error instanceof Deno.errors.NotFound)) throw error;
      }
    }

    // A build root is not itself an artifact. Walk it iteratively and select
    // the newest valid schema-v2 manifest. We compare manifest mtimes because
    // publication is the final atomic step of every compiler/codegen stage.
    // Old schema caches may coexist under build/flyruler and are deliberately
    // ignored here; explicitly selecting one still produces a version error.
    if (manifestPath === undefined) {
      const directories = [path];
      const candidates: Array<{ path: string; modifiedAt: number }> = [];
      while (directories.length > 0) {
        const directory = directories.pop()!;
        for await (const entry of Deno.readDir(directory)) {
          const entryPath = join(directory, entry.name);
          if (entry.isDirectory) {
            directories.push(entryPath);
          } else if (entry.isFile && entry.name === "manifest.json") {
            const content = JSON.parse(
              await Deno.readTextFile(entryPath),
            ) as Partial<ArtifactManifest>;
            if (
              content.schema_version === 3 && typeof content.kind === "string"
            ) {
              const info = await Deno.stat(entryPath);
              candidates.push({
                path: entryPath,
                modifiedAt: info.mtime?.getTime() ?? 0,
              });
            }
          }
        }
      }
      candidates.sort((left, right) =>
        right.modifiedAt - left.modifiedAt ||
        right.path.localeCompare(left.path)
      );
      manifestPath = candidates[0]?.path;
      if (manifestPath === undefined) {
        throw new Error(
          `No schema-v3 FlyRuler artifact found under: ${path}. ` +
            "Compile the model with the current fly-ruler first.",
        );
      }
      selectedArtifactPath = dirname(manifestPath);
    } else {
      selectedArtifactPath = path;
    }
  }

  const entryManifestPath = resolve(manifestPath);
  const pending = [entryManifestPath];
  const visited = new Set<string>();
  while (pending.length > 0) {
    const current = pending.pop()!;
    if (visited.has(current)) continue;
    visited.add(current);
    const manifest = JSON.parse(
      await Deno.readTextFile(current),
    ) as ArtifactManifest;
    if (manifest.schema_version !== 3) {
      throw new Error(
        `Unsupported FlyRuler artifact schema ${manifest.schema_version} at ` +
          `${current}; expected schema 3. Recompile the model with the current ` +
          "fly-ruler or select a newer artifact.",
      );
    }
    if (manifest.kind === "system" || manifest.kind === "bundle") {
      return {
        selectedArtifactPath,
        systemManifestPath: current,
      };
    }
    for (const dependency of Object.values(manifest.dependencies)) {
      pending.push(resolve(dirname(current), dependency));
    }
  }
  throw new Error(`Artifact has no system dependency: ${path}`);
}

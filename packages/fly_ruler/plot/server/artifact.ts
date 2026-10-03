/**
 * 编译产物关联模块：把一条仿真记录（`compiled_model.artifact_key` / `backend`）
 * 映射到产物根目录下的 manifest、system IR 与端口声明。
 *
 * 模块内只有纯函数与只读文件访问：不缓存、不抛「关联失败」类异常；找不到产物时
 * 返回 `unlinked`，校验不一致时降级为 `inferred` 并在 `warnings` 里说明原因。
 */
import { dirname, join, resolve } from "@std/path";
import type {
  ArtifactPort,
  ArtifactPortsResponse,
  ArtifactResolution,
  ArtifactStatus,
  ColumnPortMatch,
} from "./schema.ts";

/** manifest 递归查找的最大目录深度。 */
const MAX_MANIFEST_DEPTH = 6;

/** 按数据源同级约定向上寻找 `artifacts` 目录的最大层数。 */
const SOURCE_ROOT_LOOKUP_DEPTH = 3;

/** 判定为「程序（后端）产物」的 manifest kind 集合。 */
const PROGRAM_KINDS = new Set(["program", "backend", "native", "project"]);

/** 判定为「系统级」的 manifest kind 集合，其 `files.system_ir` 才是 IR 来源。 */
const SYSTEM_KINDS = new Set(["system", "bundle"]);

/** 类别到可接受端口 kind 的映射，数组顺序即消歧优先级。 */
const CATEGORY_KINDS: Record<string, string[]> = {
  x: ["state"],
  xd: ["dstate"],
  u: ["system_input", "input"],
  y: ["system_output", "output"],
  p: ["param"],
  effect: ["effect"],
};

/** 产物根与记录声明的可选信息。 */
export type ArtifactLookup = {
  /** 数据目录，用于推导默认产物根。 */
  dataDir: string;
  /** `--artifact` 指定的产物根，优先级高于数据目录推导。 */
  artifactRoot?: string | null;
  /** 单个数据源的产物根覆盖（`PlotView.artifactRoots[sourceId]`），优先级最高。 */
  override?: string | null;
  /** 数据源相对数据目录的路径，用于按「数据源同级 artifacts」约定推导产物根。 */
  sourceId?: string | null;
  /** 记录声明的产物键，来自 `compiled_model.artifact_key`。 */
  artifactKey?: string | null;
  /** 记录声明的后端名，来自 `compiled_model.backend`。 */
  backend?: string | null;
  /** 记录声明的系统执行顺序，来自 `compiled_model.execution_order`，用于同名端口消歧。 */
  executionOrder?: readonly string[] | null;
};

/** 关联过程内部使用的 manifest 候选。 */
type ManifestCandidate = {
  /** manifest 绝对路径。 */
  path: string;
  /** 解析后的 manifest 文档。 */
  document: ManifestDocument;
  /** 最后修改时间（毫秒），用于「取最新」的筛选。 */
  mtime: number;
};

/** manifest 文档中与关联相关的字段。 */
type ManifestDocument = {
  /** `schema_version`，缺失时为 `null`。 */
  schemaVersion: number | null;
  /** `kind`，缺失时为 `null`。 */
  kind: string | null;
  /** `key`，缺失时为 `null`。 */
  key: string | null;
  /** `metadata`，缺失时为空对象。 */
  metadata: Record<string, unknown>;
  /** `dependencies`，值为相对当前 manifest 所在目录的路径。 */
  dependencies: Record<string, string>;
  /** `files`，各角色到文件描述的映射（兼容数组/字符串的旧格式）。 */
  files: Record<string, unknown>;
};

/** system IR 在 manifest 中的定位信息。 */
type SystemIrEntry = {
  /** 相对 manifest 所在目录的 IR 路径。 */
  path: string;
  /** 声明的字节数。 */
  size?: number;
  /** 声明的 sha256（十六进制）。 */
  checksum?: string;
};

/**
 * 判断任意值是否为普通对象（非数组、非 null）。
 *
 * @param value 待判断的值。
 * @returns 是普通对象时返回其记录视图，否则返回 `null`。
 */
function asRecord(value: unknown): Record<string, unknown> | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return null;
  }
  return value as Record<string, unknown>;
}

/**
 * 判断文件系统错误是否为「不存在」。
 *
 * @param error 捕获到的异常。
 * @returns 是 `NotFound` 时为 `true`。
 */
function isNotFound(error: unknown): boolean {
  return error instanceof Deno.errors.NotFound;
}

/**
 * 计算字节内容的 sha256 十六进制摘要。
 *
 * @param bytes 文件字节内容。
 * @returns 小写十六进制摘要。
 */
async function sha256Hex(bytes: Uint8Array): Promise<string> {
  // 复制到独立的 `ArrayBuffer` 视图，避免 `SharedArrayBuffer` 泛型带来的类型噪音。
  const copy = new Uint8Array(bytes.byteLength);
  copy.set(bytes);
  const digest = await crypto.subtle.digest("SHA-256", copy.buffer);
  return Array.from(
    new Uint8Array(digest),
    (byte) => byte.toString(16).padStart(2, "0"),
  ).join("");
}

/**
 * 按固定优先序解析产物根目录。
 *
 * 顺序为：单数据源覆盖 → `--artifact` → 数据源同级 `artifacts`（沿数据源所在目录
 * 向上最多 {@link SOURCE_ROOT_LOOKUP_DEPTH} 层） → `<dataDir>/artifacts` →
 * `<dataDir>/../artifacts` → `<dataDir>/../../artifacts` → `<cwd>/build/flyruler`；
 * 返回第一个真实存在的目录。
 *
 * @param lookup 产物根解析所需的路径信息。
 * @returns 绝对路径；全部候选都不存在时返回 `null`。
 */
export async function resolveArtifactRoot(
  lookup: ArtifactLookup,
): Promise<string | null> {
  const candidates = [
    lookup.override,
    lookup.artifactRoot,
    ...sourceRelativeArtifactRoots(lookup.dataDir, lookup.sourceId),
    join(lookup.dataDir, "artifacts"),
    join(lookup.dataDir, "..", "artifacts"),
    join(lookup.dataDir, "..", "..", "artifacts"),
    join(Deno.cwd(), "build", "flyruler"),
  ];

  for (const candidate of candidates) {
    if (!candidate) {
      continue;
    }
    const absolute = resolve(candidate);
    try {
      const info = await Deno.stat(absolute);
      if (info.isDirectory) {
        return absolute;
      }
    } catch (error: unknown) {
      if (!isNotFound(error)) {
        throw error;
      }
    }
  }

  return null;
}

/**
 * 按「数据源同级 artifacts」约定推导产物根候选。
 *
 * 记录与产物通常并列存放，例如 `results/plant/numpy/recording/x.parquet` 的产物在
 * `results/plant/numpy/artifacts/`，因此从数据源所在目录向上逐层寻找 `artifacts`。
 *
 * @param dataDir 数据目录绝对路径。
 * @param sourceId 数据源相对数据目录的路径，缺省时返回空数组。
 * @returns 由近及远的产物根候选列表。
 */
function sourceRelativeArtifactRoots(
  dataDir: string,
  sourceId?: string | null,
): string[] {
  if (!sourceId) return [];
  const roots: string[] = [];
  let directory = dirname(join(dataDir, sourceId));
  for (let depth = 0; depth < SOURCE_ROOT_LOOKUP_DEPTH; depth += 1) {
    roots.push(join(directory, "artifacts"));
    const parent = dirname(directory);
    if (parent === directory) break;
    directory = parent;
  }
  return roots;
}

/**
 * 解析 manifest 文本为文档对象。
 *
 * @param path manifest 绝对路径。
 * @param warnings 收到警告信息（malformed 文档）的可变数组。
 * @returns 解析结果；文件缺失或 JSON 非法时返回 `null`。
 */
async function readManifestDocument(
  path: string,
  warnings: string[],
): Promise<ManifestDocument | null> {
  let text: string;
  try {
    text = await Deno.readTextFile(path);
  } catch (error: unknown) {
    if (isNotFound(error)) {
      return null;
    }
    throw error;
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    warnings.push(`Malformed manifest JSON: ${path}`);
    return null;
  }

  const record = asRecord(parsed);
  if (!record) {
    warnings.push(`Malformed manifest JSON: ${path}`);
    return null;
  }

  const metadata = asRecord(record.metadata) ?? {};
  const rawDependencies = asRecord(record.dependencies) ?? {};
  const dependencies: Record<string, string> = {};
  for (const [name, value] of Object.entries(rawDependencies)) {
    if (typeof value === "string") {
      dependencies[name] = value;
    }
  }

  return {
    schemaVersion: typeof record.schema_version === "number"
      ? record.schema_version
      : null,
    kind: typeof record.kind === "string" ? record.kind : null,
    key: typeof record.key === "string" ? record.key : null,
    metadata,
    dependencies,
    files: asRecord(record.files) ?? {},
  };
}

/**
 * 递归收集根目录下的全部 `manifest.json`。
 *
 * 深度上限为 6 层且跳过 `node_modules`，足以覆盖 `backends/<backend>/<key>`
 * 与 `programs/<backend>/<key>` 两种发布布局。
 *
 * @param root 产物根目录。
 * @param warnings 警告信息收集数组。
 * @returns 解析成功的 manifest 候选列表。
 */
async function collectManifests(
  root: string,
  warnings: string[],
): Promise<ManifestCandidate[]> {
  const candidates: ManifestCandidate[] = [];

  /**
   * 深度优先遍历目录。
   *
   * @param directory 当前目录绝对路径。
   * @param depth 相对产物根的目录深度。
   */
  async function walk(directory: string, depth: number): Promise<void> {
    if (depth > MAX_MANIFEST_DEPTH) {
      return;
    }
    const entries: Deno.DirEntry[] = [];
    try {
      for await (const entry of Deno.readDir(directory)) {
        entries.push(entry);
      }
    } catch (error: unknown) {
      if (isNotFound(error)) {
        return;
      }
      throw error;
    }

    for (const entry of entries) {
      const childPath = join(directory, entry.name);
      if (entry.isDirectory) {
        if (entry.name === "node_modules") {
          continue;
        }
        await walk(childPath, depth + 1);
        continue;
      }
      if (!entry.isFile || entry.name !== "manifest.json") {
        continue;
      }
      const document = await readManifestDocument(childPath, warnings);
      if (!document) {
        continue;
      }
      const info = await Deno.stat(childPath);
      candidates.push({
        path: childPath,
        document,
        mtime: info.mtime ? info.mtime.getTime() : 0,
      });
    }
  }

  await walk(root, 0);
  return candidates;
}

/**
 * 从候选 manifest 中挑选程序（后端）产物。
 *
 * 优先匹配 `key === artifactKey`；没有 `artifact_key` 时退化为按
 * `kind` 属于程序产物且 `metadata.backend === backend` 推断。多个命中取 mtime 最新。
 *
 * @param candidates 全部 manifest 候选。
 * @param artifactKey 记录声明的产物键。
 * @param backend 记录声明的后端名。
 * @returns 选中的候选与命中方式；无命中时返回 `null`。
 */
function selectProgramManifest(
  candidates: ManifestCandidate[],
  artifactKey: string | null,
  backend: string | null,
): { candidate: ManifestCandidate; matchedByKey: boolean } | null {
  if (artifactKey) {
    const byKey = candidates.filter((candidate) =>
      candidate.document.key === artifactKey
    );
    const latest = pickLatest(byKey);
    if (latest) {
      return { candidate: latest, matchedByKey: true };
    }
  }

  if (!backend) {
    return null;
  }
  const byBackend = candidates.filter((candidate) =>
    PROGRAM_KINDS.has(candidate.document.kind ?? "") &&
    candidate.document.metadata.backend === backend
  );
  const latest = pickLatest(byBackend);
  return latest ? { candidate: latest, matchedByKey: false } : null;
}

/**
 * 取 mtime 最新的候选。
 *
 * @param candidates 候选列表。
 * @returns 最新的候选；列表为空时返回 `null`。
 */
function pickLatest(
  candidates: ManifestCandidate[],
): ManifestCandidate | null {
  if (candidates.length === 0) {
    return null;
  }
  return candidates.reduce((latest, candidate) =>
    candidate.mtime > latest.mtime ? candidate : latest
  );
}

/**
 * 过滤掉 `null`/`undefined` 的响应字段，让未命中的字段整体省略。
 *
 * @param fields 候选字段表。
 * @returns 仅保留字符串值的字段表。
 */
function definedFields(
  fields: Record<string, string | null | undefined>,
): Record<string, string> {
  const result: Record<string, string> = {};
  for (const [key, value] of Object.entries(fields)) {
    if (typeof value === "string") {
      result[key] = value;
    }
  }
  return result;
}

/**
 * 从程序 manifest 出发沿 `dependencies` 查找系统级 manifest。
 *
 * @param start 起始候选（程序 manifest）。
 * @param warnings 警告信息收集数组。
 * @returns 含 `system_ir` 的系统 manifest；未找到时返回 `null`。
 */
async function findSystemManifest(
  start: ManifestCandidate,
  warnings: string[],
): Promise<{ path: string; document: ManifestDocument } | null> {
  const queue: Array<{ path: string; document: ManifestDocument }> = [{
    path: start.path,
    document: start.document,
  }];
  const visited = new Set<string>();

  while (queue.length > 0) {
    const current = queue.shift()!;
    if (visited.has(current.path)) {
      continue;
    }
    visited.add(current.path);

    if (
      SYSTEM_KINDS.has(current.document.kind ?? "") &&
      readSystemIrEntry(current.document) !== null
    ) {
      return current;
    }

    for (const relativePath of Object.values(current.document.dependencies)) {
      const dependencyPath = resolve(dirname(current.path), relativePath);
      const document = await readManifestDocument(dependencyPath, warnings);
      if (document) {
        queue.push({ path: dependencyPath, document });
      }
    }
  }

  return null;
}

/**
 * 读取 manifest 里的 `files.system_ir` 描述。
 *
 * 兼容三种写法：`{path, size, checksum}` 对象、`"system_ir.json"` 字符串，
 * 以及缺失。旧格式（`files: ["system_ir"]`）无法定位真实路径，按缺失处理。
 *
 * @param document 已解析的 manifest 文档。
 * @returns IR 定位信息；无法定位时返回 `null`。
 */
function readSystemIrEntry(document: ManifestDocument): SystemIrEntry | null {
  const raw = document.files.system_ir;
  if (typeof raw === "string") {
    return { path: raw };
  }
  const entry = asRecord(raw);
  const path = entry?.path;
  if (typeof path !== "string") {
    return null;
  }
  return {
    path,
    size: typeof entry?.size === "number" ? entry.size : undefined,
    checksum: typeof entry?.checksum === "string" ? entry.checksum : undefined,
  };
}

/**
 * 读取并读取校验 system IR。
 *
 * @param systemManifestPath 系统 manifest 绝对路径。
 * @param document 系统 manifest 文档。
 * @param warnings 警告信息收集数组。
 * @returns IR 绝对路径、原始 JSON 值与是否「声明一致」；IR 不可读时 `path` 为 `null`。
 */
async function loadSystemIr(
  systemManifestPath: string,
  document: ManifestDocument,
  warnings: string[],
): Promise<{ path: string | null; value: unknown }> {
  const entry = readSystemIrEntry(document);
  if (!entry) {
    warnings.push(
      `System manifest does not declare files.system_ir: ${systemManifestPath}`,
    );
    return { path: null, value: null };
  }

  const irPath = resolve(dirname(systemManifestPath), entry.path);
  let bytes: Uint8Array;
  try {
    bytes = await Deno.readFile(irPath);
  } catch (error: unknown) {
    if (isNotFound(error)) {
      warnings.push(`System IR not found: ${irPath}`);
      return { path: null, value: null };
    }
    throw error;
  }

  if (entry.size !== undefined && entry.size !== bytes.byteLength) {
    warnings.push(
      `System IR size mismatch: expected ${entry.size}, got ${bytes.byteLength} (${irPath})`,
    );
  }
  if (entry.checksum !== undefined) {
    const actual = await sha256Hex(bytes);
    if (actual !== entry.checksum) {
      warnings.push(`System IR checksum mismatch: ${irPath}`);
    }
  }

  let value: unknown;
  try {
    value = JSON.parse(new TextDecoder().decode(bytes));
  } catch {
    warnings.push(`Malformed system IR JSON: ${irPath}`);
    return { path: irPath, value: null };
  }

  return { path: irPath, value };
}

/**
 * 加载记录对应的产物：解析根、定位 manifest 与 IR，并汇总为关联结果。
 *
 * @param lookup 记录声明与路径信息。
 * @returns `resolution` 为三态关联结果，`ports` 为 IR 端口（无 IR 时为空数组）。
 */
async function loadArtifact(
  lookup: ArtifactLookup,
): Promise<{ resolution: ArtifactResolution; ports: ArtifactPort[] }> {
  const warnings: string[] = [];
  const root = await resolveArtifactRoot(lookup);
  const build = (
    status: ArtifactStatus,
    extra: Record<string, string | null | undefined> = {},
  ): ArtifactResolution => ({
    ...(root ? { root } : {}),
    status,
    warnings,
    ...definedFields(extra),
  });

  if (!root) {
    warnings.push("No artifact root directory found");
    return { resolution: build("unlinked"), ports: [] };
  }

  const artifactKey = lookup.artifactKey ?? null;
  const backend = lookup.backend ?? null;
  const candidates = await collectManifests(root, warnings);
  const selection = selectProgramManifest(candidates, artifactKey, backend);

  if (!selection) {
    warnings.push(
      artifactKey
        ? `No artifact manifest declares key "${artifactKey}" under ${root}`
        : `No artifact manifest matches backend "${
          backend ?? "unknown"
        }" under ${root}`,
    );
    return { resolution: build("unlinked"), ports: [] };
  }

  const program = selection.candidate;
  // 记录声明的 artifact_key 未命中、只能按 backend 命中时，关联只能是推断结果。
  let status: ArtifactStatus = selection.matchedByKey ? "exact" : "inferred";
  if (!selection.matchedByKey) {
    warnings.push(
      artifactKey
        ? `Artifact key "${artifactKey}" not found; matched the newest "${backend}" manifest by backend`
        : "Record does not declare compiled_model.artifact_key; matched the newest manifest by backend",
    );
  }

  const system = await findSystemManifest(program, warnings);
  if (!system) {
    warnings.push(
      `No system manifest reachable from dependencies of ${program.path}`,
    );
    return {
      resolution: build(status, {
        manifestPath: program.path,
        backendKey: program.document.key,
      }),
      ports: [],
    };
  }

  const warningsBeforeIr = warnings.length;
  const ir = await loadSystemIr(system.path, system.document, warnings);
  if (warnings.length > warningsBeforeIr) {
    // IR 缺失、大小/校验和不一致或 JSON 非法：端口仍尽力解析，但状态降级为推断。
    status = "inferred";
  }

  return {
    resolution: build(status, {
      manifestPath: program.path,
      systemIrPath: ir.path,
      backendKey: program.document.key,
      systemKey: system.document.key,
    }),
    ports: collectPortsFromSystemIr(ir.value),
  };
}

/**
 * 解析记录与编译产物的关联结果。
 *
 * @param lookup 记录声明与路径信息。
 * @returns 三态关联结果；无法关联时为 `unlinked`。
 */
export async function resolveArtifact(
  lookup: ArtifactLookup,
): Promise<ArtifactResolution> {
  return (await loadArtifact(lookup)).resolution;
}

/**
 * 采集产物的端口声明并匹配给定的列名。
 *
 * @param lookup 记录声明、路径信息与数据源的全部列名。
 * @returns 端口列表与「列名 → 端口」匹配表（未匹配的列不出现）。
 */
export async function collectArtifactPorts(
  lookup: ArtifactLookup & { columns: string[] },
): Promise<ArtifactPortsResponse> {
  const loaded = await loadArtifact(lookup);
  return {
    ports: loaded.ports,
    columns: matchColumnsToPorts(
      lookup.columns,
      loaded.ports,
      lookup.executionOrder ?? [],
    ),
  };
}

/**
 * 从 system IR 中收集全部端口声明，额外合成效果端口。
 *
 * 递归遍历顶层 `system_inputs`/`system_outputs`、各 block 的
 * `inputs`/`outputs`/`states`/`discrete_states`/`params` 以及 `subsystems`；
 * `effect_output_paths`（效果名 → 公开路径）合成 `kind: "effect"` 的端口，
 * 未声明公开路径的效果回退为 `<block.key>::<name>`。
 *
 * @param systemIr 已解析的 system IR JSON（任意值，结构不符时返回空数组）。
 * @returns 端口列表，字段照抄 IR。
 */
export function collectPortsFromSystemIr(systemIr: unknown): ArtifactPort[] {
  const ports: ArtifactPort[] = [];
  collectSystemPorts(asRecord(systemIr), ports);
  return ports;
}

/**
 * 递归收集单个 system（含子系统）的端口。
 *
 * @param system system IR 记录视图。
 * @param ports 输出数组。
 */
function collectSystemPorts(
  system: Record<string, unknown> | null,
  ports: ArtifactPort[],
): void {
  if (!system) {
    return;
  }

  for (const field of ["system_inputs", "system_outputs"] as const) {
    const fallbackKind = field === "system_inputs"
      ? "system_input"
      : "system_output";
    for (const item of portValues(system[field])) {
      pushPort(item, ports, fallbackKind);
    }
  }

  const blocks = asRecord(system.blocks);
  if (blocks) {
    // 用 blocks 的映射键（如 `Root.plant`）作为 owner，而不是 block 内部的短 `key`。
    for (const [owner, block] of Object.entries(blocks)) {
      collectBlockPorts(asRecord(block), ports, owner);
    }
  }

  const subsystems = system.subsystems;
  if (Array.isArray(subsystems)) {
    for (const subsystem of subsystems) {
      collectSystemPorts(asRecord(subsystem), ports);
    }
  }
}

/**
 * 收集单个 block 的端口与效果输出。
 *
 * @param block block 记录视图。
 * @param ports 输出数组。
 */
function collectBlockPorts(
  block: Record<string, unknown> | null,
  ports: ArtifactPort[],
  ownerKey: string,
): void {
  if (!block) {
    return;
  }

  const groups: Array<[string, string]> = [
    ["inputs", "input"],
    ["outputs", "output"],
    ["states", "state"],
    ["discrete_states", "dstate"],
    ["params", "param"],
  ];
  for (const [field, fallbackKind] of groups) {
    for (const item of portValues(block[field])) {
      pushPort(item, ports, fallbackKind);
    }
  }

  // 优先用完整的 owner 路径；IR 只给出短 key 时补上 blocks 映射键。
  const owner = typeof block.key === "string" && block.key.includes(".")
    ? block.key
    : ownerKey;
  const effectPaths = asRecord(block.effect_output_paths) ?? {};
  const effects = asRecord(block.effects) ?? {};
  for (const name of Object.keys(effects)) {
    const declared = effectPaths[name];
    const path = typeof declared === "string"
      ? declared
      : owner
      ? `${owner}::${name}`
      : name;
    ports.push({ name, path, kind: "effect" });
  }
  for (const [name, declared] of Object.entries(effectPaths)) {
    if (typeof declared !== "string" || name in effects) {
      continue;
    }
    ports.push({ name, path: declared, kind: "effect" });
  }
}

/**
 * 归一化 IR 里的端口容器：真实 IR 既可能是「名字 → 端口」的映射，
 * 也可能是端口数组，两种都要能遍历。
 *
 * @param value IR 中的端口容器。
 * @returns 端口值数组；结构不符时返回空数组。
 */
function portValues(value: unknown): unknown[] {
  if (Array.isArray(value)) {
    return value;
  }
  const record = asRecord(value);
  return record ? Object.values(record) : [];
}

/**
 * 把一个 IR 端口记录转换为 `ArtifactPort`。
 *
 * @param value IR 中的端口值。
 * @param ports 输出数组。
 * @param fallbackKind 端口未声明 `kind`/`signal_kind` 时使用的类别。
 */
function pushPort(
  value: unknown,
  ports: ArtifactPort[],
  fallbackKind: string,
): void {
  const record = asRecord(value);
  const name = record?.name;
  const path = record?.path;
  if (typeof name !== "string" || typeof path !== "string") {
    return;
  }

  const port: ArtifactPort = {
    name,
    path,
    kind: typeof record?.kind === "string"
      ? record.kind
      : typeof record?.signal_kind === "string"
      ? record.signal_kind
      : fallbackKind,
  };

  if (Array.isArray(record?.dim)) {
    port.dim = record.dim.filter((item): item is number =>
      typeof item === "number"
    );
  }
  if (typeof record?.dtype === "string") {
    port.dtype = record.dtype;
  }
  if (typeof record?.description === "string") {
    port.description = record.description;
  }
  if (typeof record?.unit === "string") {
    port.unit = record.unit;
  }
  if (typeof record?.manifold === "string") {
    port.manifold = record.manifold;
  }
  if (typeof record?.representation === "string") {
    port.representation = record.representation;
  }
  if (record && "default_value" in record) {
    port.default_value = record.default_value;
  }

  ports.push(port);
}

/** 解析后的记录列名。 */
export type ParsedRecordedColumn = {
  /** 类别前缀，例如 `x`/`y`/`effect`。 */
  category: string;
  /** 类别之后的记录名，例如 `Root.ss::position`。 */
  name: string;
  /** `[...]` 内的分量下标；无下标时为空字符串。 */
  component: string;
};

/**
 * 解析记录列名 `category:name[index]`。
 *
 * @param column Parquet 列名。
 * @returns 解析结果；不含类别前缀时返回 `null`。
 */
export function parseRecordedColumn(
  column: string,
): ParsedRecordedColumn | null {
  const separator = column.indexOf(":");
  if (separator <= 0) {
    return null;
  }
  const category = column.slice(0, separator);
  const remainder = column.slice(separator + 1);
  const bracket = remainder.indexOf("[");
  if (bracket === -1) {
    return { category, name: remainder, component: "" };
  }
  const name = remainder.slice(0, bracket);
  const closing = remainder.indexOf("]", bracket);
  const component = closing === -1
    ? remainder.slice(bracket + 1)
    : remainder.slice(bracket + 1, closing);
  return { category, name, component };
}

/**
 * 归一化记录名/端口路径：`::` 与 `/` 统一为 `.`，去掉前导点。
 *
 * @param value 记录名或端口路径。
 * @returns 归一化后的点号路径。
 */
export function normalizeArtifactName(value: string): string {
  return value.replaceAll("::", ".").replaceAll("/", ".").replace(/^\.+/, "");
}

/**
 * 取归一化路径的最后一段。
 *
 * @param value 记录名或端口路径。
 * @returns 末段名称。
 */
function shortArtifactName(value: string): string {
  const normalized = normalizeArtifactName(value);
  const index = normalized.lastIndexOf(".");
  return index === -1 ? normalized : normalized.slice(index + 1);
}

/**
 * 取端口路径的 owner 部分（最后一个 `::` 之前），并归一化为点号路径。
 *
 * @param path 端口路径。
 * @returns owner 路径；顶层端口无 owner 时为空字符串。
 */
function artifactOwner(path: string): string {
  const index = path.lastIndexOf("::");
  return index === -1 ? "" : normalizeArtifactName(path.slice(0, index));
}

/**
 * 判断列名是否与端口「完整」匹配：归一化路径相等，或与端口短名相等。
 *
 * @param name 记录名。
 * @param port 端口声明。
 * @returns 命中时为 `true`。
 */
function isFullNameMatch(name: string, port: ArtifactPort): boolean {
  if (name === port.name) {
    return true;
  }
  return normalizeArtifactName(name) === normalizeArtifactName(port.path);
}

/**
 * 判断列名是否与端口「短名」匹配（去掉 owner 前缀后相等）。
 *
 * @param name 记录名。
 * @param port 端口声明。
 * @returns 命中时为 `true`。
 */
function isShortNameMatch(name: string, port: ArtifactPort): boolean {
  const short = shortArtifactName(name);
  return short === port.name || short === shortArtifactName(port.path);
}

/**
 * 判断端口 owner 是否落在系统执行顺序内。
 *
 * @param port 端口声明。
 * @param executionOrder `compiled_model.execution_order`。
 * @returns 端口 owner 命中执行顺序时为 `true`。
 */
function matchesExecutionOrder(
  port: ArtifactPort,
  executionOrder: readonly string[],
): boolean {
  const owner = artifactOwner(port.path);
  if (!owner) {
    return false;
  }
  return executionOrder.some((entry) => {
    const normalized = normalizeArtifactName(entry);
    return owner === normalized || owner.startsWith(`${normalized}.`);
  });
}

/**
 * 在候选端口集合中消歧并产出匹配结果。
 *
 * 依次尝试：kind 优先级（`CATEGORY_KINDS` 的数组顺序）→ `execution_order`；
 * 只有唯一命中才返回结果，否则视为「未关联模型」。
 *
 * @param pool 候选端口。
 * @param kinds 该类别可接受的 kind 顺序。
 * @param executionOrder 系统执行顺序。
 * @param confidence 命中时写入的置信度。
 * @returns 匹配结果；无法唯一确定时返回 `null`。
 */
function resolvePortMatch(
  pool: ArtifactPort[],
  kinds: string[],
  executionOrder: readonly string[],
  confidence: ColumnPortMatch["confidence"],
): ColumnPortMatch | null {
  let narrowed = pool;

  if (narrowed.length > 1 && kinds.length > 1) {
    for (const kind of kinds) {
      const byKind = narrowed.filter((port) => (port.kind ?? "") === kind);
      if (byKind.length === 1) {
        return toColumnPortMatch(byKind[0]!, confidence);
      }
      if (byKind.length > 1) {
        narrowed = byKind;
        break;
      }
    }
  }

  if (narrowed.length > 1 && executionOrder.length > 0) {
    const byOrder = narrowed.filter((port) =>
      matchesExecutionOrder(port, executionOrder)
    );
    if (byOrder.length === 1) {
      return toColumnPortMatch(byOrder[0]!, confidence);
    }
    if (byOrder.length > 1) {
      narrowed = byOrder;
    }
  }

  return narrowed.length === 1
    ? toColumnPortMatch(narrowed[0]!, confidence)
    : null;
}

/**
 * 组装单列匹配结果。
 *
 * @param port 命中的端口。
 * @param confidence 置信度。
 * @returns 列→端口匹配结果；`component` 为端口的所属编译单元路径（如 `Root.plant`，
 * 系统级端口则为 `Root`），与 `src/types/index.ts` 中 `ColumnPortMatch.component` 的语义一致。
 */
function toColumnPortMatch(
  port: ArtifactPort,
  confidence: ColumnPortMatch["confidence"],
): ColumnPortMatch {
  return {
    portPath: port.path,
    component: artifactOwner(port.path),
    confidence,
  };
}

/**
 * 把记录列名匹配到 IR 端口。
 *
 * 匹配分三级：① 归一化完整路径或端口短名相等；② 去掉 owner 前缀后的短名相等；
 * ③ 仅类别相符。①②命中唯一即为 `exact`；③只有在类别唯一且宿端口唯一时才给出
 * `inferred`；其余情况不写入结果（前端显示「未关联模型」）。
 *
 * @param columns 数据源的全部列名。
 * @param ports 产物声明的端口。
 * @param executionOrder 系统执行顺序，用于同名端口的消歧。
 * @returns 列名到端口匹配的映射。
 */
export function matchColumnsToPorts(
  columns: readonly string[],
  ports: readonly ArtifactPort[],
  executionOrder: readonly string[] = [],
): Record<string, ColumnPortMatch> {
  const matches: Record<string, ColumnPortMatch> = {};

  for (const column of columns) {
    const parsed = parseRecordedColumn(column);
    if (!parsed) {
      continue;
    }
    const kinds = CATEGORY_KINDS[parsed.category];
    if (!kinds) {
      continue;
    }
    const candidates = ports.filter((port) => kinds.includes(port.kind ?? ""));
    if (candidates.length === 0) {
      continue;
    }

    const fullMatches = candidates.filter((port) =>
      isFullNameMatch(parsed.name, port)
    );
    const match = fullMatches.length > 0
      ? resolvePortMatch(
        fullMatches,
        kinds,
        executionOrder,
        "exact",
      )
      : resolvePortMatch(
        candidates.filter((port) => isShortNameMatch(parsed.name, port)),
        kinds,
        executionOrder,
        "exact",
      ) ??
        resolvePortMatch(candidates, kinds, executionOrder, "inferred");

    if (match) {
      matches[column] = match;
    }
  }

  return matches;
}

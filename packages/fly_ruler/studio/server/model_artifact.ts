import { dirname, resolve } from "@std/path";
import { collectPortsFromSystemIr, parseRecordedColumn } from "./artifact.ts";
import { createHttpError } from "./schema.ts";
import type {
  ArtifactPort,
  ArtifactPortsResponse,
  ArtifactResolution,
  ColumnPortMatch,
} from "../src/types/index.ts";
import type { ModelSnapshot, StudioResource } from "../src/types/studio.ts";
import type { createResourceRegistry } from "./resource_registry.ts";
type Registry = Awaited<ReturnType<typeof createResourceRegistry>>;
type Lookup = ArtifactResolution & ArtifactPortsResponse;
const schemas = new Set([2, 3, 4, 5]);
const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const validPorts = (value: unknown) =>
  record(value) &&
  Object.values(value).every((port) =>
    record(port) && typeof port.name === "string" &&
    typeof port.path === "string" && Array.isArray(port.dim) &&
    port.dim.every((size) => Number.isSafeInteger(size) && size > 0)
  );
function compilerVariableName(
  port: ArtifactPort,
  categoryPorts: ArtifactPort[],
): string {
  const shortName = (candidate: ArtifactPort) => {
    const separator = candidate.path.lastIndexOf("::");
    return separator < 0 ? candidate.path : candidate.path.slice(separator + 2);
  };
  const short = shortName(port);
  const duplicate = categoryPorts.filter((item) => shortName(item) === short)
    .length > 1;
  if (!duplicate) return short;
  const separator = port.path.lastIndexOf("::");
  const owner = separator < 0 ? "" : port.path.slice(0, separator);
  const name = separator < 0 ? port.path : port.path.slice(separator + 2);
  const parts = owner ? owner.split(".") : [];
  if (parts[0] === "Root") parts.shift();
  return parts.length ? `${parts.join(".")}.${name}` : name;
}
function validSystem(value: unknown): boolean {
  if (!record(value)) return false;
  const blocks = record(value.blocks) &&
    Object.values(value.blocks).every((block) =>
      record(block) && typeof block.key === "string" &&
      typeof block.type_id === "string" && record(block.config) &&
      validPorts(block.inputs) && validPorts(block.outputs) &&
      validPorts(block.states) && validPorts(block.discrete_states) &&
      validPorts(block.params)
    );
  const connections = Array.isArray(value.connections) &&
    value.connections.every((edge) =>
      record(edge) && typeof edge.src === "string" &&
      typeof edge.dst === "string"
    );
  const systemPorts = (ports: unknown) =>
    Array.isArray(ports) &&
    ports.every((port) =>
      record(port) && typeof port.name === "string" &&
      typeof port.path === "string" && Array.isArray(port.dim) &&
      port.dim.every((size) => Number.isSafeInteger(size) && size > 0)
    );
  return value.schema === "fly-ruler.system-ir" &&
    typeof value.name === "string" && blocks && connections &&
    systemPorts(value.system_inputs) && systemPorts(value.system_outputs) &&
    record(value.resources) && Array.isArray(value.subsystems) &&
    value.subsystems.every(validSystem);
}
export function createModelArtifactService(registry: Registry) {
  const cache = new Map<string, Lookup>();
  const snapshot = async (
    resourceId: string,
    requireChecksum = false,
  ): Promise<ModelSnapshot> => {
    const resource = registry.getResource(resourceId);
    if (resource.kind !== "model") {
      throw createHttpError(400, "Resource is not a model manifest");
    }
    if (resource.missing) {
      throw createHttpError(404, "Model manifest is missing");
    }
    const queue = [resource.path],
      seen = new Set<string>(),
      systems: Array<
        { path: string; key: string; entry: Record<string, unknown> }
      > = [];
    while (queue.length) {
      const manifestPath = queue.shift();
      if (manifestPath === undefined) continue;
      if (seen.has(manifestPath)) continue;
      seen.add(manifestPath);
      const document = JSON.parse(
        await Deno.readTextFile(manifestPath),
      ) as Record<string, unknown>;
      if (
        typeof document.schema_version !== "number" ||
        !schemas.has(document.schema_version)
      ) {
        throw createHttpError(
          422,
          `Unsupported model manifest schema: ${manifestPath}`,
        );
      }
      if (
        typeof document.files !== "object" || document.files === null ||
        Array.isArray(document.files)
      ) {
        throw createHttpError(
          422,
          `Manifest files must be an object: ${manifestPath}`,
        );
      }
      const entryValue = (document.files as Record<string, unknown>).system_ir;
      if (
        (document.kind === "system" || document.kind === "bundle") &&
        entryValue !== undefined
      ) {
        if (typeof document.key !== "string") {
          throw createHttpError(422, "System manifest is missing key");
        }
        const entry = typeof entryValue === "string"
          ? { path: entryValue }
          : entryValue;
        if (
          typeof entry !== "object" || entry === null || !("path" in entry) ||
          typeof entry.path !== "string"
        ) throw createHttpError(422, "Invalid system_ir entry");
        systems.push({
          path: manifestPath,
          key: document.key,
          entry: entry as Record<string, unknown>,
        });
      }
      if (
        typeof document.dependencies === "object" &&
        document.dependencies !== null && !Array.isArray(document.dependencies)
      ) {
        for (
          const value of Object.values(
            document.dependencies as Record<string, unknown>,
          )
        ) {
          if (typeof value !== "string") {
            throw createHttpError(422, `Invalid dependency in ${manifestPath}`);
          }
          const path = resolve(dirname(manifestPath), value);
          const info = await Deno.lstat(path);
          if (
            info.isSymlink || !info.isFile || await Deno.realPath(path) !== path
          ) {
            throw createHttpError(
              422,
              "Declared model dependency must be a regular file without symlink traversal",
            );
          }
          queue.push(path);
        }
      }
    }
    if (systems.length !== 1) {
      throw createHttpError(
        422,
        systems.length === 0
          ? "Model dependency graph has no system IR"
          : "Model dependency graph has ambiguous system IR",
      );
    }
    const selected = systems[0];
    if (!selected) throw createHttpError(422, "System IR resolution failed");
    const irPath = resolve(dirname(selected.path), String(selected.entry.path));
    const info = await Deno.lstat(irPath);
    if (
      info.isSymlink || !info.isFile || await Deno.realPath(irPath) !== irPath
    ) throw createHttpError(422, "System IR must be a declared regular file");
    const bytes = await Deno.readFile(irPath);
    if (
      typeof selected.entry.size === "number" &&
      selected.entry.size !== bytes.length
    ) throw createHttpError(422, "System IR size mismatch");
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    const checksum = [...new Uint8Array(digest)].map((byte) =>
      byte.toString(16).padStart(2, "0")
    ).join("");
    if (requireChecksum && typeof selected.entry.checksum !== "string") {
      throw createHttpError(
        422,
        "Exact association requires a system IR checksum",
      );
    }
    if (
      typeof selected.entry.checksum === "string" &&
      selected.entry.checksum.replace(/^sha256:/, "") !== checksum
    ) throw createHttpError(422, "System IR checksum mismatch");
    const system: unknown = JSON.parse(new TextDecoder().decode(bytes));
    if (!validSystem(system)) {
      throw createHttpError(422, "Invalid system IR structure");
    }
    return {
      resourceId,
      identity: `${selected.key}:${checksum}`,
      manifestPath: resource.path,
      system: system as ModelSnapshot["system"],
    };
  };
  const resolveSource = async (sourceId: string): Promise<Lookup> => {
    const cached = cache.get(sourceId);
    if (cached) return cached;
    const summaries = await registry.data.listFiles();
    const source = summaries.find((entry) => entry.id === sourceId);
    if (!source) throw createHttpError(404, "Unknown data source");
    const key = source.metadata?.artifact_key ??
      source.metadata?.compiled_model?.artifact_key;
    const warnings: string[] = [];
    if (!key) {
      return {
        status: "unlinked",
        warnings: ["Source metadata has no artifact_key."],
        ports: [],
        columns: {},
      };
    }
    const matches: StudioResource[] = [];
    for (const resource of registry.resources.values()) {
      if (resource.kind !== "model" || resource.missing) continue;
      try {
        const manifest = JSON.parse(
          await Deno.readTextFile(resource.path),
        ) as Record<string, unknown>;
        if (manifest.key === key) matches.push(resource);
      } catch (error) {
        if (error instanceof Error) {
          warnings.push(
            `Invalid model manifest ${resource.path}: ${error.message}`,
          );
        } else throw error;
      }
    }
    if (matches.length !== 1) {
      return {
        status: "unlinked",
        warnings: [
          ...warnings,
          matches.length === 0
            ? `No model manifest matches artifact_key ${key}.`
            : `Ambiguous model manifests match artifact_key ${key}.`,
        ],
        ports: [],
        columns: {},
      };
    }
    let model: ModelSnapshot;
    try {
      model = await snapshot(matches[0]!.id, true);
    } catch (error) {
      if (error instanceof Error) {
        return {
          status: "unlinked",
          warnings: [...warnings, error.message],
          ports: [],
          columns: {},
        };
      }
      throw error;
    }
    const ports = collectPortsFromSystemIr(model.system);
    const structure = await registry.data.getStructure(sourceId);
    const columns: Record<string, ColumnPortMatch> = {};
    const categories: Record<string, string[]> = {
      x: ["state"],
      xd: ["dstate"],
      u: ["system_input"],
      y: ["system_output"],
      p: ["param"],
      effect: ["effect"],
    };
    const rootInputPaths = new Set(
      model.system.system_inputs.map((port) => port.path),
    );
    const rootOutputPaths = new Set(
      model.system.system_outputs.map((port) => port.path),
    );
    for (const column of structure.columns) {
      const parsed = parseRecordedColumn(column);
      if (!parsed) continue;
      const reconstructed = `${parsed.category}:${parsed.name}${
        parsed.component ? `[${parsed.component}]` : ""
      }`;
      if (reconstructed !== column) {
        warnings.push(`Malformed component path: ${column}`);
        continue;
      }
      const compatible = categories[parsed.category] ?? [];
      const categoryPorts = ports.filter((port) => {
        if (!compatible.includes(port.kind ?? "")) return false;
        if (parsed.category === "u") return rootInputPaths.has(port.path);
        if (parsed.category === "y") return rootOutputPaths.has(port.path);
        return true;
      });
      const candidates = categoryPorts.filter((port) =>
        port.path === parsed.name ||
        compilerVariableName(port, categoryPorts) === parsed.name
      );
      if (candidates.length !== 1) {
        if (candidates.length > 1) {
          warnings.push(`Ambiguous exact port match: ${column}`);
        }
        continue;
      }
      const port = candidates[0];
      if (!port) continue;
      let indices: number[] | undefined;
      if (parsed.component) {
        if (!/^\d+(?:,\d+)*$/.test(parsed.component)) {
          warnings.push(`Invalid component index: ${column}`);
          continue;
        }
        const dimensions = port.dim;
        if (
          !dimensions || !dimensions.length ||
          dimensions.some((n) => !Number.isSafeInteger(n) || n <= 0)
        ) {
          warnings.push(`Port dimension is unavailable or invalid: ${column}`);
          continue;
        }
        indices = parsed.component.split(",").map(Number);
        if (indices.length === 1 && dimensions.length > 1) {
          const flat = indices[0] ?? -1;
          const total = dimensions.reduce((product, size) => product * size, 1);
          if (flat < 0 || flat >= total) {
            warnings.push(
              `Component index is outside the port dimension: ${column}`,
            );
            continue;
          }
          const expanded = Array<number>(dimensions.length);
          let remainder = flat;
          let valid = true;
          for (let axis = dimensions.length - 1; axis >= 0; axis--) {
            const dimension = dimensions[axis];
            if (dimension === undefined) {
              valid = false;
              break;
            }
            expanded[axis] = remainder % dimension;
            remainder = Math.floor(remainder / dimension);
          }
          if (!valid) {
            warnings.push(`Invalid port dimension: ${column}`);
            continue;
          }
          indices = expanded;
        } else if (
          indices.length !== dimensions.length ||
          indices.some((index, axis) => {
            const dimension = dimensions[axis];
            return !Number.isSafeInteger(index) || index < 0 ||
              dimension === undefined || index >= dimension;
          })
        ) {
          warnings.push(
            `Component index is outside the port dimension: ${column}`,
          );
          continue;
        }
      }
      columns[column] = {
        portPath: port.path,
        component: port.path.includes("::")
          ? port.path.slice(0, port.path.lastIndexOf("::"))
          : "",
        confidence: "exact",
        modelResourceId: model.resourceId,
        modelIdentity: model.identity,
        ...(indices ? { indices } : {}),
      };
    }
    const result: Lookup = {
      status: "exact",
      modelResourceId: model.resourceId,
      modelIdentity: model.identity,
      manifestPath: model.manifestPath,
      warnings,
      ports,
      columns,
    };
    cache.set(sourceId, result);
    return result;
  };
  return { snapshot, resolveSource, invalidate: () => cache.clear() };
}

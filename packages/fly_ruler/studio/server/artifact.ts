import type { ArtifactPort } from "../src/types/index.ts";
function asRecord(value: unknown): Record<string, unknown> | null {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null;
}
function portValues(value: unknown): unknown[] {
  if (Array.isArray(value)) return value;
  const record = asRecord(value);
  return record ? Object.values(record) : [];
}
function pushPort(
  value: unknown,
  ports: ArtifactPort[],
  fallbackKind: string,
): void {
  const record = asRecord(value);
  if (!record) return;
  const name = record.name, path = record.path;
  if (typeof name !== "string" || typeof path !== "string") return;
  const port: ArtifactPort = {
    name,
    path,
    kind: typeof record.kind === "string"
      ? record.kind
      : typeof record.signal_kind === "string"
      ? record.signal_kind
      : fallbackKind,
  };
  if (
    Array.isArray(record.dim) &&
    record.dim.every((item) => typeof item === "number")
  ) port.dim = record.dim;
  if (typeof record.dtype === "string") port.dtype = record.dtype;
  if (typeof record.description === "string") {
    port.description = record.description;
  }
  if (typeof record.unit === "string") port.unit = record.unit;
  if (typeof record.manifold === "string") port.manifold = record.manifold;
  if (typeof record.representation === "string") {
    port.representation = record.representation;
  }
  if ("default_value" in record) port.default_value = record.default_value;
  ports.push(port);
}
function collectSystemPorts(
  system: Record<string, unknown> | null,
  ports: ArtifactPort[],
): void {
  if (!system) return;
  for (const field of ["system_inputs", "system_outputs"] as const) {
    const kind = field === "system_inputs" ? "system_input" : "system_output";
    for (const item of portValues(system[field])) pushPort(item, ports, kind);
  }
  const blocks = asRecord(system.blocks);
  if (blocks) {
    for (const [owner, value] of Object.entries(blocks)) {
      const block = asRecord(value);
      if (!block) continue;
      for (
        const [field, kind] of [
          ["inputs", "input"],
          ["outputs", "output"],
          ["states", "state"],
          ["discrete_states", "dstate"],
          ["params", "param"],
        ] as const
      ) {
        for (const item of portValues(block[field])) {
          pushPort(item, ports, kind);
        }
      }
      const canonicalOwner =
        typeof block.key === "string" && block.key.includes(".")
          ? block.key
          : owner;
      const declared = asRecord(block.effect_output_paths) ?? {};
      const effects = asRecord(block.effects) ?? {};
      for (const name of Object.keys(effects)) {
        ports.push({
          name,
          path: typeof declared[name] === "string"
            ? declared[name] as string
            : `${canonicalOwner}::${name}`,
          kind: "effect",
        });
      }
      for (
        const [name, path] of Object.entries(declared)
      ) {
        if (typeof path === "string" && !(name in effects)) {
          ports.push({ name, path, kind: "effect" });
        }
      }
    }
  }
  if (Array.isArray(system.subsystems)) {
    for (const child of system.subsystems) {
      collectSystemPorts(asRecord(child), ports);
    }
  }
}
/** Extract declared ports from a validated system IR snapshot. */
export function collectPortsFromSystemIr(systemIr: unknown): ArtifactPort[] {
  const ports: ArtifactPort[] = [];
  collectSystemPorts(asRecord(systemIr), ports);
  return ports;
}
export type ParsedRecordedColumn = {
  category: string;
  name: string;
  component: string;
};
/** Parse the category, exact owner/name and optional component suffix. */
export function parseRecordedColumn(
  column: string,
): ParsedRecordedColumn | null {
  const separator = column.indexOf(":");
  if (separator <= 0) return null;
  const remainder = column.slice(separator + 1);
  const match = /^(.*?)(?:\[(.*?)\])?$/.exec(remainder);
  if (!match || !match[1]) return null;
  return {
    category: column.slice(0, separator),
    name: match[1],
    component: match[2] ?? "",
  };
}

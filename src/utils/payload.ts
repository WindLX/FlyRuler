export interface ExternalPayloadRef {
  __flyruler_payload__: "external_array";
  kind?: string;
  path?: string;
  role?: string;
  asset_key?: string;
  shape?: number[];
  dtype?: string;
  size?: number;
  checksum?: string;
  summary?: string;
}

export function isExternalPayloadRef(value: unknown): value is ExternalPayloadRef {
  return (
    typeof value === "object" &&
    value !== null &&
    "__flyruler_payload__" in value &&
    (value as Record<string, unknown>).__flyruler_payload__ === "external_array"
  );
}

export function formatPayloadRef(value: ExternalPayloadRef): string {
  if (value.summary) return value.summary;
  const dtype = value.dtype ?? "array";
  const shape = value.shape ? `[${value.shape.join(",")}]` : "";
  const key = value.asset_key ? ` -> assets:${value.asset_key}` : "";
  return `external array ${dtype}${shape}${key}`;
}

export function previewDefaultValue(value: unknown): string {
  if (value === undefined) return "";
  if (isExternalPayloadRef(value)) return formatPayloadRef(value);
  if (Array.isArray(value)) {
    return value.length > 3 ? "inline default" : JSON.stringify(value);
  }
  if (typeof value === "object" && value !== null) return "inline default";
  return String(value);
}

import { z } from "zod";
import { buildVariableTree } from "./data.ts";
import type {
  CurveData,
  CurveSelection,
  DataSourceSummary,
  FileStructure,
} from "../src/types/index.ts";

type LiveRow = Record<string, number | string | boolean | null>;
type LiveSource = {
  id: string;
  columns: string[];
  metadata: DataSourceSummary["metadata"];
  rows: LiveRow[];
  ended: boolean;
};

type LiveEvent =
  | {
    type: "schema";
    source_id: string;
    columns: string[];
    metadata?: Record<string, unknown>;
  }
  | { type: "append"; source_id: string; rows: LiveRow[] }
  | { type: "reset"; source_id: string }
  | { type: "end"; source_id: string }
  | { type: "subscribe"; source_id?: string };

const liveMessageSchema = z.discriminatedUnion("type", [
  z.object({
    type: z.literal("schema"),
    source_id: z.string().min(1),
    columns: z.array(z.string()).min(3),
    metadata: z.record(z.string(), z.unknown()).optional(),
  }),
  z.object({
    type: z.literal("append"),
    source_id: z.string().min(1),
    rows: z.array(
      z.record(
        z.string(),
        z.union([z.number(), z.string(), z.boolean(), z.null()]),
      ),
    ),
  }),
  z.object({
    type: z.literal("reset"),
    source_id: z.string().min(1),
  }),
  z.object({
    type: z.literal("end"),
    source_id: z.string().min(1),
  }),
  z.object({
    type: z.literal("subscribe"),
    source_id: z.string().min(1).optional(),
  }),
]);

const DEFAULT_RETENTION_SECONDS = 120;
const DEFAULT_MAX_POINTS = 200_000;

export function createLiveManager(options?: {
  retentionSeconds?: number;
  maxPoints?: number;
  onCatalogChanged?: () => void;
}) {
  const retentionSeconds = options?.retentionSeconds ??
    DEFAULT_RETENTION_SECONDS;
  const maxPoints = options?.maxPoints ?? DEFAULT_MAX_POINTS;
  const sources = new Map<string, LiveSource>();
  const sockets = new Set<WebSocket>();
  const viewers = new Set<{ socket: WebSocket; sourceId: string | null }>();

  function hasSource(sourceId: string): boolean {
    return sources.has(sourceId);
  }

  function listSources(): DataSourceSummary[] {
    return [...sources.values()]
      .map((source) => ({
        id: source.id,
        name: `Live: ${source.id}`,
        size: source.rows.length,
        metadata: {
          ...source.metadata,
          timestamp: source.metadata?.timestamp ?? new Date().toISOString(),
          save_timestamp: source.metadata?.save_timestamp ??
            new Date().toISOString(),
          total_records: source.rows.length,
          columns: source.columns,
        },
      }))
      .sort((left, right) => left.name.localeCompare(right.name));
  }

  function getStructure(sourceId: string): FileStructure {
    const source = requireSource(sourceId);
    const times = source.rows
      .map((row) => Number(row.time))
      .filter((value) => Number.isFinite(value));
    const batches = [
      ...new Set(
        source.rows.map((row) => Number(row.batch)).filter(Number.isFinite),
      ),
    ].sort((left, right) => left - right);
    return {
      batches: batches.length > 0 ? batches : [0],
      time_range: {
        min: times.length > 0 ? Math.min(...times) : 0,
        max: times.length > 0 ? Math.max(...times) : 0,
      },
      variables: buildVariableTree(source.columns),
      columns: source.columns,
    };
  }

  function querySeries(request: {
    selections: CurveSelection[];
    timeRange?: { start: number; end: number };
    maxPoints?: number;
  }): { series: CurveData[] } {
    const series: CurveData[] = [];
    for (const selection of request.selections) {
      const source = requireSource(selection.sourceId);
      let rows = source.rows.filter((row) =>
        Number(row.batch ?? 0) === selection.batch
      );
      if (request.timeRange) {
        rows = rows.filter((row) => {
          const time = Number(row.time);
          return time >= request.timeRange!.start &&
            time <= request.timeRange!.end;
        });
      }
      rows = downsampleRows(rows, request.maxPoints ?? 2000);
      const points = rows
        .map((row) =>
          [Number(row.time), Number(row[selection.column])] as [number, number]
        )
        .filter(([time, value]) =>
          Number.isFinite(time) && Number.isFinite(value)
        );
      const values = points.map((point) => point[1]);
      const first = points[0];
      const last = points.at(-1);
      series.push({
        key: `${selection.sourceId}::${selection.batch}::${selection.column}`,
        sourceId: selection.sourceId,
        batch: selection.batch,
        column: selection.column,
        points,
        stats: points.length > 0
          ? {
            min: Math.min(...values),
            max: Math.max(...values),
            last: last?.[1] ?? 0,
            start: first?.[0] ?? 0,
            end: last?.[0] ?? 0,
          }
          : undefined,
      });
    }
    return { series };
  }

  function handleSocket(socket: WebSocket) {
    let viewer: { socket: WebSocket; sourceId: string | null } | null = null;
    sockets.add(socket);

    socket.onmessage = (event) => {
      try {
        const parsed = liveMessageSchema.parse(
          JSON.parse(String(event.data)),
        ) as LiveEvent;
        if (parsed.type === "subscribe") {
          if (viewer) {
            viewers.delete(viewer);
          }
          viewer = { socket, sourceId: parsed.source_id ?? null };
          viewers.add(viewer);
          sendSnapshot(socket, parsed.source_id);
          return;
        }
        applyProducerMessage(parsed);
      } catch (error) {
        send(socket, {
          type: "error",
          message: error instanceof Error ? error.message : String(error),
        });
      }
    };

    socket.onclose = () => {
      sockets.delete(socket);
      if (viewer) {
        viewers.delete(viewer);
      }
    };
  }

  function close() {
    for (const socket of sockets) {
      try {
        socket.close();
      } catch {
        // ignore close errors during shutdown
      }
    }
    sockets.clear();
    viewers.clear();
  }

  function applyProducerMessage(
    message: Exclude<LiveEvent, { type: "subscribe" }>,
  ) {
    if (message.type === "schema") {
      const existing = sources.get(message.source_id);
      const source: LiveSource = {
        id: message.source_id,
        columns: message.columns,
        metadata: normalizeLiveMetadata(message.metadata, message.columns),
        rows: existing?.rows ?? [],
        ended: false,
      };
      sources.set(message.source_id, source);
      options?.onCatalogChanged?.();
      broadcast(message.source_id, {
        type: "schema",
        source_id: source.id,
        columns: source.columns,
        metadata: source.metadata,
      });
      return;
    }

    if (message.type === "append") {
      const source = sources.get(message.source_id) ??
        createImplicitSource(message.source_id);
      source.rows.push(...message.rows);
      trimRows(source);
      broadcast(message.source_id, {
        type: "append",
        source_id: message.source_id,
        rows: message.rows,
      });
      return;
    }

    if (message.type === "reset") {
      const source = requireSource(message.source_id);
      source.rows = [];
      source.ended = false;
      broadcast(message.source_id, {
        type: "reset",
        source_id: message.source_id,
      });
      return;
    }

    const source = requireSource(message.source_id);
    source.ended = true;
    broadcast(message.source_id, {
      type: "status",
      source_id: message.source_id,
      ended: true,
    });
  }

  function createImplicitSource(sourceId: string): LiveSource {
    const source: LiveSource = {
      id: sourceId,
      columns: ["batch", "step", "time"],
      metadata: normalizeLiveMetadata({}, ["batch", "step", "time"]),
      rows: [],
      ended: false,
    };
    sources.set(sourceId, source);
    options?.onCatalogChanged?.();
    return source;
  }

  function trimRows(source: LiveSource) {
    if (source.rows.length > maxPoints) {
      source.rows = source.rows.slice(source.rows.length - maxPoints);
    }
    const latestTime = Number(source.rows.at(-1)?.time);
    if (!Number.isFinite(latestTime)) {
      return;
    }
    const minTime = latestTime - retentionSeconds;
    source.rows = source.rows.filter((row) => Number(row.time) >= minTime);
  }

  function sendSnapshot(socket: WebSocket, requestedSourceId?: string) {
    const selected = requestedSourceId
      ? [...sources.values()].filter((source) =>
        source.id === requestedSourceId
      )
      : [...sources.values()];
    for (const source of selected) {
      send(socket, {
        type: "schema",
        source_id: source.id,
        columns: source.columns,
        metadata: source.metadata,
      });
      if (source.rows.length > 0) {
        send(socket, {
          type: "append",
          source_id: source.id,
          rows: source.rows,
        });
      }
    }
  }

  function broadcast(sourceId: string, payload: Record<string, unknown>) {
    for (const viewer of viewers) {
      if (viewer.sourceId !== null && viewer.sourceId !== sourceId) {
        continue;
      }
      send(viewer.socket, payload);
    }
  }

  function requireSource(sourceId: string): LiveSource {
    const source = sources.get(sourceId);
    if (!source) {
      const error = new Error(`Live source not found: ${sourceId}`);
      (error as Error & { statusCode: number }).statusCode = 404;
      throw error;
    }
    return source;
  }

  return {
    handleSocket,
    hasSource,
    listSources,
    getStructure,
    querySeries,
    close,
  };
}

function normalizeLiveMetadata(
  metadata: Record<string, unknown> | undefined,
  columns: string[],
): DataSourceSummary["metadata"] {
  return {
    timestamp: typeof metadata?.timestamp === "string"
      ? metadata.timestamp
      : new Date().toISOString(),
    save_timestamp: new Date().toISOString(),
    total_records: 0,
    columns,
    ...(metadata as DataSourceSummary["metadata"]),
    backend: typeof metadata?.backend === "string"
      ? metadata.backend
      : typeof (metadata?.compiled_model as { backend?: unknown } | undefined)
          ?.backend ===
          "string"
      ? (metadata?.compiled_model as { backend: string }).backend
      : "live",
    live: true,
  } as DataSourceSummary["metadata"];
}

function downsampleRows(rows: LiveRow[], maxPoints: number): LiveRow[] {
  if (rows.length <= maxPoints) {
    return rows;
  }
  const step = Math.max(1, Math.floor(rows.length / maxPoints));
  return rows.filter((_, index) =>
    index % step === 0 || index === rows.length - 1
  );
}

function send(socket: WebSocket, payload: Record<string, unknown>) {
  if (socket.readyState !== WebSocket.OPEN) {
    return;
  }
  socket.send(JSON.stringify(payload));
}

import { basename, join, normalize, resolve } from "@std/path";
import { DuckDBConnection } from "@duckdb/node-api";
import { z } from "zod";
import type {
  CurveData,
  CurveSelection,
  DataSourceSummary,
  FileStructure,
  VariableTree,
} from "../src/types/index.ts";

const SKIP_COLUMNS = new Set(["batch", "step", "time"]);

const dataRequestSchema = z.object({
  filename: z.string().min(1),
  batch_idx: z.number().int(),
  columns: z.array(z.string()).min(1),
  t_start: z.number().optional(),
  t_end: z.number().optional(),
  max_points: z.number().int().positive().optional(),
});

const seriesSelectionSchema = z.object({
  sourceId: z.string().min(1),
  batch: z.number().int(),
  column: z.string().min(1),
});

const seriesQuerySchema = z.object({
  selections: z.array(seriesSelectionSchema).min(1),
  timeRange: z
    .object({
      start: z.number(),
      end: z.number(),
    })
    .optional(),
  maxPoints: z.number().int().positive().optional(),
});

type DuckConnection = Awaited<ReturnType<typeof DuckDBConnection.create>>;
type RowObject = Record<string, unknown>;
type DataResponsePayload = {
  total_rows: number;
  returned_rows: number;
  data: Record<string, number[]>;
};
type SeriesQueryResponse = {
  series: CurveData[];
};

export async function createDataAccess(dataDir: string) {
  const resolvedDataDir = resolve(dataDir);
  const connection = await DuckDBConnection.create();

  return {
    dataDir: resolvedDataDir,
    listFiles: () => listFiles(resolvedDataDir),
    getStructure: (filename: string) =>
      getStructure(connection, resolvedDataDir, filename),
    querySeries: (request: unknown) =>
      querySeries(connection, resolvedDataDir, request),
    queryData: (request: unknown) =>
      queryData(connection, resolvedDataDir, request),
    async close() {
      const closable = connection as DuckConnection & {
        close?: () => Promise<void>;
        closeSync?: () => void;
      };
      if (typeof closable.close === "function") {
        await closable.close();
        return;
      }
      closable.closeSync?.();
    },
  };
}

async function listFiles(dataDir: string): Promise<DataSourceSummary[]> {
  let entries: Deno.DirEntry[];

  try {
    entries = [];
    for await (const entry of Deno.readDir(dataDir)) {
      entries.push(entry);
    }
  } catch (error: unknown) {
    if (isNotFound(error)) {
      return [];
    }
    throw error;
  }

  const files = await Promise.all(
    entries
      .filter((entry) => entry.isFile && entry.name.endsWith(".parquet"))
      .map(async (entry) => {
        const filePath = join(dataDir, entry.name);
        const fileStat = await Deno.stat(filePath);
        const stem = basename(entry.name, ".parquet");
        const metadataPath = join(dataDir, `${stem}_metadata.json`);

        return {
          id: stem,
          name: stem,
          size: fileStat.size,
          metadata: await readMetadata(metadataPath),
        } satisfies DataSourceSummary;
      }),
  );

  files.sort((left, right) => left.name.localeCompare(right.name));
  return files;
}

async function getStructure(
  connection: DuckConnection,
  dataDir: string,
  filename: string,
): Promise<FileStructure> {
  const parquetPath = await resolveParquetPath(dataDir, filename);
  const source = parquetSource(parquetPath);

  const [batchesRows, timeRows, schemaRows] = await Promise.all([
    runRowObjects(
      connection,
      `select distinct batch::bigint as batch from ${source} order by batch`,
    ),
    runRowObjects(
      connection,
      `select min(time)::double as t_min, max(time)::double as t_max from ${source}`,
    ),
    runRowObjects(connection, `describe select * from ${source}`),
  ]);

  const columns = schemaRows.map((row) => String(row.column_name));

  return {
    batches: batchesRows.map((row) => Number(row.batch)),
    time_range: {
      min: Number(timeRows[0]?.t_min ?? 0),
      max: Number(timeRows[0]?.t_max ?? 0),
    },
    variables: buildVariableTree(columns),
    columns,
  };
}

async function querySeries(
  connection: DuckConnection,
  dataDir: string,
  request: unknown,
): Promise<SeriesQueryResponse> {
  const parsed = seriesQuerySchema.parse(request);
  const groups = new Map<string, CurveSelection[]>();

  for (const selection of parsed.selections) {
    const key = `${selection.sourceId}::${selection.batch}`;
    const group = groups.get(key);
    if (group) {
      group.push(selection);
    } else {
      groups.set(key, [selection]);
    }
  }

  const curves: CurveData[] = [];

  for (const groupedSelections of groups.values()) {
    const first = groupedSelections[0];
    if (!first) {
      continue;
    }

    const uniqueColumns = [
      ...new Set(groupedSelections.map((item) => item.column)),
    ];
    const response = await queryData(connection, dataDir, {
      filename: first.sourceId,
      batch_idx: first.batch,
      columns: uniqueColumns,
      t_start: parsed.timeRange?.start,
      t_end: parsed.timeRange?.end,
      max_points: parsed.maxPoints,
    });

    const timeValues = response.data.time ?? [];

    for (const selection of groupedSelections) {
      const valueSeries = response.data[selection.column] ?? [];
      const points: Array<[number, number]> = [];

      for (
        let index = 0;
        index < Math.min(timeValues.length, valueSeries.length);
        index += 1
      ) {
        const time = timeValues[index];
        const value = valueSeries[index];
        if (
          typeof time === "number" &&
          Number.isFinite(time) &&
          typeof value === "number" &&
          Number.isFinite(value)
        ) {
          points.push([time, value]);
        }
      }

      const numericValues = points.map((point) => point[1]);
      const firstPoint = points[0];
      const lastPoint = points.at(-1);

      curves.push({
        key: createCurveKey(
          selection.sourceId,
          selection.batch,
          selection.column,
        ),
        sourceId: selection.sourceId,
        batch: selection.batch,
        column: selection.column,
        points,
        stats: points.length > 0
          ? {
            min: Math.min(...numericValues),
            max: Math.max(...numericValues),
            last: lastPoint ? lastPoint[1] : 0,
            start: firstPoint ? firstPoint[0] : 0,
            end: lastPoint ? lastPoint[0] : 0,
          }
          : undefined,
      });
    }
  }

  return { series: curves };
}

async function queryData(
  connection: DuckConnection,
  dataDir: string,
  request: unknown,
): Promise<DataResponsePayload> {
  const parsedRequest = dataRequestSchema.parse(request);
  const parquetPath = await resolveParquetPath(dataDir, parsedRequest.filename);
  const source = parquetSource(parquetPath);
  const selectedColumns = ["time", ...parsedRequest.columns];
  const maxPoints = parsedRequest.max_points ?? 2000;
  const predicates = [`batch = ${parsedRequest.batch_idx}`];

  if (parsedRequest.t_start !== undefined) {
    predicates.push(
      `time >= ${normalizeNumber(parsedRequest.t_start, "t_start")}`,
    );
  }

  if (parsedRequest.t_end !== undefined) {
    predicates.push(`time <= ${normalizeNumber(parsedRequest.t_end, "t_end")}`);
  }

  const baseQuery = [
    `select ${selectedColumns.map(quoteIdentifier).join(", ")}`,
    `from ${source}`,
    `where ${predicates.join(" and ")}`,
    "order by time",
  ].join(" ");

  const countRows = await runRowObjects(
    connection,
    `select count(*)::bigint as total_rows from (${baseQuery}) as filtered_data`,
  );
  const totalRows = Number(countRows[0]?.total_rows ?? 0);

  let finalQuery = baseQuery;
  if (totalRows > maxPoints) {
    const step = Math.max(1, Math.floor(totalRows / maxPoints));
    finalQuery = `
      with numbered as (
        select row_number() over () as row_num, * from (${baseQuery}) as filtered_data
      )
      select * exclude (row_num)
      from numbered
      where ((row_num - 1) % ${step}) = 0 or row_num = ${totalRows}
      order by time
    `;
  }

  const data = await runColumnsObject(connection, finalQuery);

  return {
    total_rows: totalRows,
    returned_rows: Array.isArray(data.time) ? data.time.length : 0,
    data,
  };
}

async function resolveParquetPath(
  dataDir: string,
  filename: string,
): Promise<string> {
  const safeName = basename(filename);
  if (!safeName || safeName !== filename) {
    throw createNotFoundError("File not found");
  }

  const parquetPath = normalize(resolve(dataDir, `${safeName}.parquet`));
  const dataDirNormalized = normalize(dataDir);
  const sep = Deno.build.os === "windows" ? "\\" : "/";
  const dataDirWithSep = dataDirNormalized.endsWith(sep)
    ? dataDirNormalized
    : dataDirNormalized + sep;
  if (!parquetPath.startsWith(dataDirWithSep)) {
    throw createNotFoundError("File not found");
  }

  try {
    const fileStat = await Deno.stat(parquetPath);
    if (!fileStat.isFile) {
      throw createNotFoundError("File not found");
    }
  } catch (error: unknown) {
    if (isNotFound(error)) {
      throw createNotFoundError("File not found");
    }
    throw error;
  }

  return parquetPath;
}

async function readMetadata(
  metadataPath: string,
): Promise<DataSourceSummary["metadata"] | undefined> {
  try {
    const content = await Deno.readTextFile(metadataPath);
    return normalizeMetadata(
      JSON.parse(content) as DataSourceSummary["metadata"],
    );
  } catch (error: unknown) {
    if (isNotFound(error)) {
      return undefined;
    }
    throw error;
  }
}

function normalizeMetadata(
  metadata: DataSourceSummary["metadata"] | undefined,
): DataSourceSummary["metadata"] | undefined {
  if (!metadata) {
    return undefined;
  }

  const cm = metadata.compiled_model;

  return {
    ...metadata,
    backend: metadata.backend ?? cm?.backend,
    dt: metadata.dt ?? cm?.dt,
    n_x: cm?.n_x ?? metadata.n_x,
    n_u: cm?.n_u ?? metadata.n_u,
    n_y: cm?.n_y ?? metadata.n_y,
    execution_order: cm?.execution_order ?? metadata.execution_order,
  };
}

async function runRowObjects(
  connection: DuckConnection,
  sql: string,
): Promise<RowObject[]> {
  const reader = await connection.runAndReadAll(sql);
  return reader.getRowObjectsJson() as RowObject[];
}

async function runColumnsObject(
  connection: DuckConnection,
  sql: string,
): Promise<Record<string, number[]>> {
  const reader = await connection.runAndReadAll(sql);
  return reader.getColumnsObjectJson() as Record<string, number[]>;
}

export function buildVariableTree(columns: string[]): VariableTree {
  const tree: VariableTree = {};

  for (const column of columns) {
    if (SKIP_COLUMNS.has(column) || !column.includes(":")) {
      continue;
    }

    const separatorIndex = column.indexOf(":");
    const category = column.slice(0, separatorIndex);
    const remainder = column.slice(separatorIndex + 1);
    if (!tree[category]) {
      tree[category] = {};
    }

    if (remainder.includes("[")) {
      const bracketIndex = remainder.indexOf("[");
      const variableName = remainder.slice(0, bracketIndex);
      const index = remainder.slice(bracketIndex);
      const variableNode = tree[category][variableName];

      if (!Array.isArray(variableNode)) {
        tree[category][variableName] = [];
      }

      (tree[category][variableName] as Array<{ index: string; path: string }>)
        .push({
          index,
          path: column,
        });
      continue;
    }

    tree[category][remainder] = {
      path: column,
    };
  }

  for (const category of Object.keys(tree)) {
    for (const variableName of Object.keys(tree[category] ?? {})) {
      const variableNode = tree[category]?.[variableName];
      if (Array.isArray(variableNode)) {
        variableNode.sort((left, right) =>
          left.index?.localeCompare(right.index ?? "") ?? 0
        );
      }
    }
  }

  return tree;
}

function parquetSource(filePath: string): string {
  return `read_parquet(${quoteLiteral(filePath)})`;
}

function quoteIdentifier(identifier: string): string {
  return `"${identifier.replaceAll('"', '""')}"`;
}

function quoteLiteral(value: string): string {
  return `'${value.replaceAll("'", "''")}'`;
}

function normalizeNumber(value: number, name: string): number {
  if (!Number.isFinite(value)) {
    throw new Error(`${name} must be a finite number`);
  }
  return value;
}

function createCurveKey(
  sourceId: string,
  batch: number,
  column: string,
): string {
  return `${sourceId}::${batch}::${column}`;
}

function isNotFound(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    "code" in error &&
    (error as Record<string, unknown>).code === "ENOENT"
  );
}

function createNotFoundError(message: string): Error {
  const error = new Error(message);
  (error as Error & { statusCode: number }).statusCode = 404;
  return error;
}

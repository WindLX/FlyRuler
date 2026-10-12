/**
 * Parquet 数据访问层：读取显式登记的数据资源、读取结构并按请求查询曲线，SQL 在 DuckDB 内执行。
 * 对外只暴露经过 Zod 校验的请求；文件路径与列名在拼接 SQL 前都会做转义或白名单校验。
 */
import { resolve } from "@std/path";
import { DuckDBConnection } from "@duckdb/node-api";
import {
  type CurveData,
  type CurveSelection,
  type DataSourceSummary,
  DEFAULT_MAX_POINTS,
  type FileStructure,
  type VariableTree,
} from "../src/types/index.ts";
import {
  type CatalogEntry,
  dataRequestSchema,
  seriesQuerySchema,
} from "./schema.ts";

/** 系统列，不进入变量树，也不作为可绘制曲线暴露给前端。 */
const SKIP_COLUMNS = new Set(["batch", "step", "time"]);

// HTTP 请求体校验规则集中在 `server/schema.ts`，本模块只负责执行与数据整形。

/** DuckDB 连接类型别名。 */
type DuckConnection = Awaited<ReturnType<typeof DuckDBConnection.create>>;
/** 行式查询结果。 */
type RowObject = Record<string, unknown>;
/** 内部单源查询响应体。 */
type DataResponsePayload = {
  /** 过滤后、降采样前的总行数。 */
  total_rows: number;
  /** 实际返回的行数。 */
  returned_rows: number;
  /** 列名到数值序列的映射。 */
  data: Record<string, number[]>;
};
/** `POST /api/series/query` 的响应体。 */
type SeriesQueryResponse = {
  /** 按选择顺序展开的曲线数据。 */
  series: CurveData[];
};

/**
 * 创建数据访问实例并在内部持有一个 DuckDB 连接。
 *
 * @param dataDir 会话工作目录，创建时解析为绝对路径。
 * @returns 包含登记资源列表、结构读取、两类查询与 `close` 的访问对象。
 */
export async function createDataAccess(
  dataDir: string,
  registeredPaths: Map<string, string>,
) {
  const resolvedDataDir = resolve(dataDir);
  const connection = await DuckDBConnection.create();

  return {
    dataDir: resolvedDataDir,
    listFiles: () => listRegisteredFiles(registeredPaths),
    getStructure: (filename: string) =>
      getStructure(connection, resolvedDataDir, filename, registeredPaths),
    querySeries: (request: unknown) =>
      querySeries(connection, resolvedDataDir, request, registeredPaths),
    queryData: (request: unknown) =>
      queryData(connection, resolvedDataDir, request, registeredPaths),
    close() {
      connection.closeSync();
    },
  };
}

async function listRegisteredFiles(
  paths: Map<string, string>,
): Promise<CatalogEntry[]> {
  const result: CatalogEntry[] = [];
  for (const [id, path] of paths) {
    const info = await Deno.stat(path);
    result.push({
      id,
      name: id,
      size: info.size,
      metadata: await readMetadata(path.slice(0, -8) + "_metadata.json"),
      path,
      columns: null,
      time_range: null,
      backend: null,
      execution_order: [],
    });
  }
  return result.sort((a, b) => a.id.localeCompare(b.id));
}

/**
 * 读取单个数据源的结构：批次列表、时间范围与按 `category:path[index]` 归类的变量树。
 *
 * @param connection 复用的 DuckDB 连接。
 * @param dataDir 会话工作目录（路径查找由登记表精确完成）。
 * @param filename 数据源相对路径（含 `.parquet`）。
 * @returns 前端用于构建变量树的结构对象；文件不存在时抛 404。
 */
async function getStructure(
  connection: DuckConnection,
  dataDir: string,
  filename: string,
  registeredPaths: Map<string, string>,
): Promise<FileStructure> {
  const parquetPath = await resolveParquetPath(
    dataDir,
    filename,
    registeredPaths,
  );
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
    batchStarts: Object.fromEntries(
      (await runRowObjects(
        connection,
        `select batch::bigint as batch, min(time)::double as start from ${source} group by batch`,
      )).map((row) => [String(row.batch), Number(row.start)]),
    ),
    time_range: {
      min: Number(timeRows[0]?.t_min ?? 0),
      max: Number(timeRows[0]?.t_max ?? 0),
    },
    variables: buildVariableTree(columns),
    columns,
  };
}

/**
 * 查询一组曲线：按 `sourceId::batch` 归并后复用 `queryData`，再拆成逐曲线的点列与统计量。
 *
 * @param connection 复用的 DuckDB 连接。
 * @param dataDir 会话工作目录（路径查找由登记表精确完成）。
 * @param request 未经校验的请求体，内部用 `seriesQuerySchema` 解析。
 * @returns 每条选择对应一条 `CurveData`，`key` 为 `JSON [sourceId, batch, column]`。
 */
async function querySeries(
  connection: DuckConnection,
  dataDir: string,
  request: unknown,
  registeredPaths: Map<string, string>,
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
    }, registeredPaths);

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

/**
 * 查询单批次的一组列，并在总行数超过 `maxPoints` 时按等间隔行号降采样。
 *
 * `max_points` 省略时使用共享常量 `DEFAULT_MAX_POINTS`，保证前后端默认一致；降采样用
 * `row_number()` 取 `(row_num - 1) % step == 0` 的行，并始终保留最后一行。
 *
 * @param connection 复用的 DuckDB 连接。
 * @param dataDir 数据目录。
 * @param request 未经校验的请求体，内部用 `dataRequestSchema` 解析。
 * @returns 总行数、实际返回行数与列名到数值序列的映射。
 */
async function queryData(
  connection: DuckConnection,
  dataDir: string,
  request: unknown,
  registeredPaths: Map<string, string>,
): Promise<DataResponsePayload> {
  const parsedRequest = dataRequestSchema.parse(request);
  const parquetPath = await resolveParquetPath(
    dataDir,
    parsedRequest.filename,
    registeredPaths,
  );
  const source = parquetSource(parquetPath);
  const selectedColumns = ["time", ...parsedRequest.columns];
  const maxPoints = parsedRequest.max_points ?? DEFAULT_MAX_POINTS;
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

/**
 * 把数据源 id 解析为资源登记表中的 Parquet 绝对路径。
 *
 * 只接受登记表中的精确路径，并确认目标仍是未经过符号链接的普通文件。
 *
 * @param dataDir 会话工作目录（当前由登记表路径替代目录拼接）。
 * @param filename 数据源 id。
 * @returns 可交给 `read_parquet` 的绝对文件路径。
 */
async function resolveParquetPath(
  _dataDir: string,
  filename: string,
  registeredPaths: Map<string, string>,
): Promise<string> {
  const path = registeredPaths.get(filename);
  if (!path) throw createNotFoundError("Unknown registered Parquet source");
  const actual = await Deno.realPath(path).catch((error: unknown) => {
    if (isNotFound(error)) {
      throw createNotFoundError("Registered Parquet file is missing");
    }
    throw error;
  });
  if (actual !== path) {
    throw createNotFoundError("Registered Parquet path changed");
  }
  const info = await Deno.lstat(path);
  if (!info.isFile || info.isSymlink) {
    throw createNotFoundError(
      "Registered Parquet source is not a regular file",
    );
  }
  return path;
}

/**
 * 读取 `<stem>_metadata.json`。
 *
 * @param metadataPath 元数据文件绝对路径。
 * @returns 规范化后的元数据；文件不存在时返回 `undefined`。
 */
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

/**
 * 规范化元数据：只认 `CompiledModel.dump()` 写出的真实键，并把这些字段提升到顶层，
 * 供前端卡片直接读取。`dump()` 的键为 `backend`/`target`/`dt`/`n_x`/`n_u`/`n_y`/
 * `n_e`/`execution_order`/`artifact_key`；其中 `n_e` 在共享契约里尚无对应字段，
 * 故不透出。
 *
 * @param metadata 原始 JSON 元数据。
 * @returns 字段补齐后的元数据；入参为空时返回 `undefined`。
 */
function normalizeMetadata(
  metadata: DataSourceSummary["metadata"] | undefined,
): DataSourceSummary["metadata"] | undefined {
  if (!metadata) {
    return undefined;
  }

  const compiled = metadata.compiled_model;

  return {
    ...metadata,
    backend: metadata.backend ?? compiled?.backend,
    target: metadata.target ?? compiled?.target,
    dt: metadata.dt ?? compiled?.dt,
    n_x: metadata.n_x ?? compiled?.n_x,
    n_u: metadata.n_u ?? compiled?.n_u,
    n_y: metadata.n_y ?? compiled?.n_y,
    execution_order: metadata.execution_order ?? compiled?.execution_order,
    artifact_key: metadata.artifact_key ?? compiled?.artifact_key,
  };
}

/**
 * 执行 SQL 并以行对象数组返回结果。
 */
async function runRowObjects(
  connection: DuckConnection,
  sql: string,
): Promise<RowObject[]> {
  const reader = await connection.runAndReadAll(sql);
  return reader.getRowObjectsJson() as RowObject[];
}

/**
 * 执行 SQL 并以列对象返回结果，值统一为数值序列。
 */
async function runColumnsObject(
  connection: DuckConnection,
  sql: string,
): Promise<Record<string, number[]>> {
  const reader = await connection.runAndReadAll(sql);
  const raw = reader.getColumnsObjectJson() as Record<string, unknown[]>;
  return Object.fromEntries(
    Object.entries(raw).map(([column, values]) => [
      column,
      values.map((value) => {
        if (typeof value === "number") return value;
        if (typeof value === "string") return Number(value);
        return Number.NaN;
      }),
    ]),
  );
}

/**
 * 把扁平列名构建成 `category -> variable` 的变量树。
 *
 * 跳过系统列 `batch`/`step`/`time` 与不含 `:` 的列；`category:name[index]` 形式会归到
 * `category.name` 下的数组并按 `index` 排序，普通 `category:name` 则作为叶节点。
 *
 * @param columns Parquet 全部列名。
 * @returns 前端可直接渲染的变量树。
 */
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

/** 构造 `read_parquet('<转义后的路径>')` 表表达式。 */
function parquetSource(filePath: string): string {
  return `read_parquet(${quoteLiteral(filePath)})`;
}

/** 双引号包裹标识符并转义内部引号，防止列名注入。 */
function quoteIdentifier(identifier: string): string {
  return `"${identifier.replaceAll('"', '""')}"`;
}

/** 单引号包裹字符串字面量并转义内部引号，防止路径注入。 */
function quoteLiteral(value: string): string {
  return `'${value.replaceAll("'", "''")}'`;
}

/** 校验数值为有限数，否则抛出带字段名的错误。 */
function normalizeNumber(value: number, name: string): number {
  if (!Number.isFinite(value)) {
    throw new Error(`${name} must be a finite number`);
  }
  return value;
}

/** 按 `JSON [sourceId, batch, column]` 生成曲线唯一键，与前端 `CurveKey` 契约一致。 */
function createCurveKey(
  sourceId: string,
  batch: number,
  column: string,
): string {
  return JSON.stringify([sourceId, batch, column]);
}

/** 判断错误是否为 ENOENT（文件/目录不存在）。 */
function isNotFound(error: unknown): boolean {
  return (
    typeof error === "object" &&
    error !== null &&
    "code" in error &&
    (error as Record<string, unknown>).code === "ENOENT"
  );
}

/** 构造带 `statusCode = 404` 的错误，供统一错误处理返回 404。 */
function createNotFoundError(message: string): Error {
  const error = new Error(message);
  (error as Error & { statusCode: number }).statusCode = 404;
  return error;
}

/**
 * `fr-studio` 服务端 HTTP 契约的唯一定义处：所有请求体校验、响应结构、产物关联与模板
 * 落盘相关的 Zod schema 与推导类型都集中在这里，供 `server/*` 与测试共同引用。
 *
 * 约定：前端共享类型仍是 `src/types/index.ts`，本模块只负责服务端边界的校验与
 * 「产物/模板」这类新增契约；两边字段必须保持同步。
 */
import { z } from "zod";
import type { FileMetadata } from "../src/types/index.ts";

// ── 通用工具 ────────────────────────────────────────────────────────────────

/**
 * 构造带 HTTP 状态码的错误，供 `server/app.ts` 的统一错误处理读取。
 *
 * @param status HTTP 状态码，例如缺参数用 400。
 * @param message 面向调用方的错误信息，会作为响应体的 `detail`。
 * @returns 附带只读 `statusCode` 的 `Error` 实例。
 */
export function createHttpError(status: number, message: string): Error {
  const error = new Error(message);
  (error as Error & { statusCode: number }).statusCode = status;
  return error;
}

// ── 数据查询契约（原 `server/data.ts` 内联 schema） ────────────────────────

/** 内部单源查询的请求体校验规则。 */
export const dataRequestSchema = z.object({
  /** 已登记 Parquet 资源 id。 */
  filename: z.string().min(1),
  /** 目标批次号。 */
  batch_idx: z.number().int(),
  /** 要取出的列名，遵循 `category:path[index]` 契约。 */
  columns: z.array(z.string()).min(1),
  /** 可选时间窗起点（秒）。 */
  t_start: z.number().optional(),
  /** 可选时间窗终点（秒）。 */
  t_end: z.number().optional(),
  /** 降采样上限，省略时使用查询层共享默认值。 */
  max_points: z.number().int().positive().optional(),
});

/** 内部单源查询请求体推导类型。 */
export type DataRequest = z.infer<typeof dataRequestSchema>;

/** `POST /api/series/query` 中单条曲线选择。 */
export const seriesSelectionSchema = z.object({
  /** 数据源 id。 */
  sourceId: z.string().min(1),
  /** 批次号。 */
  batch: z.number().int(),
  /** 列名，遵循 `category:path[index]` 契约。 */
  column: z.string().min(1),
});

/** 单条曲线选择推导类型。 */
export type SeriesSelection = z.infer<typeof seriesSelectionSchema>;

/** `POST /api/series/query` 的请求体校验规则。 */
export const seriesQuerySchema = z.object({
  /** 至少一条曲线选择。 */
  selections: z.array(seriesSelectionSchema).min(1),
  /** 可选时间窗，`start`/`end` 单位为秒。 */
  timeRange: z
    .object({
      start: z.number(),
      end: z.number(),
    })
    .optional(),
  /** 每条曲线的降采样上限，省略时使用查询层共享默认值。 */
  maxPoints: z.number().int().positive().optional(),
});

/** `POST /api/series/query` 请求体推导类型。 */
export type SeriesQueryRequest = z.infer<typeof seriesQuerySchema>;

/** `POST /api/script/run` 的请求体校验规则。 */
export const scriptRunRequestSchema = z.object({
  /** 已登记脚本资源 id。 */
  scriptId: z.string().min(1),
  /** 可选执行超时（毫秒），省略时用服务端默认值。 */
  timeoutMs: z.number().int().positive().optional(),
});

/** `POST /api/export/python` 的请求体校验规则。 */
export const exportRequestSchema = z.object({
  /** 待导出的视图对象，结构由 `resolveView` 进一步校验。 */
  view: z.unknown(),
  /** 导出目录。 */
  outputDir: z.string().min(1),
  /** 是否一并导出数据文件。 */
  includeData: z.boolean(),
});

// ── 目录卡片契约 ──────────────────────────────────────────────────────────

/** `/api/catalog` 的已登记数据源摘要与结构字段。 */
export type CatalogEntry = {
  /** 已登记资源 id。 */
  id: string;
  /** 用于展示的根内相对路径。 */
  name: string;
  /** 文件字节数。 */
  size: number;
  /** 同名 `<stem>_metadata.json` 的内容。 */
  metadata?: FileMetadata;
  /** Parquet 文件的实际路径。 */
  path: string;
  /** Parquet 列数；元数据缺失时为 `null`。 */
  columns: number | null;
  /** 记录时间跨度（秒）；无法读取时为 `null`。 */
  time_range: { min: number; max: number } | null;
  /** 编译后端名；元数据缺失时为 `null`。 */
  backend: string | null;
  /** 系统执行顺序；元数据缺失时为空数组。 */
  execution_order: string[];
};

// ── 统一错误体 ────────────────────────────────────────────────────────────

/** 统一错误响应体：`detail` 必有，其余按场景出现。 */
export const errorResponseSchema = z.object({
  /** 人类可读的错误信息。 */
  detail: z.string(),
  /** 开发模式下的调用栈。 */
  stack: z.string().optional(),
  /** 脚本超时标记（仅超时错误出现，且恒为 `true`）。 */
  timeout: z.literal(true).optional(),
  /** 脚本子进程 stdout（脚本类错误出现）。 */
  stdout: z.string().optional(),
  /** 脚本子进程 stderr（脚本类错误出现）。 */
  stderr: z.string().optional(),
});

/** 统一错误体推导类型。 */
export type ErrorResponse = z.infer<typeof errorResponseSchema>;

// ── 脚本执行契约 ──────────────────────────────────────────────────────────

/** 脚本成功产出时返回的视图载荷。 */
export const scriptRunPayloadSchema = z.object({
  /** 脚本生成的视图，结构与 `PlotView` 一致。 */
  view: z.unknown(),
  /** 脚本产生的非致命警告。 */
  warnings: z.array(z.string()),
});

/** 脚本视图载荷推导类型。 */
export type ScriptRunPayload = z.infer<typeof scriptRunPayloadSchema>;

/**
 * `POST /api/script/run` 的响应体。
 *
 * 子进程完成（含非零退出与被超时 kill）一律 200：`result` 仅在脚本成功产出视图时
 * 出现；超时时 `timeout` 为 `true` 且没有 `result`。
 */
export const scriptRunResultSchema = z.object({
  /** 脚本成功产出视图时出现。 */
  result: scriptRunPayloadSchema.optional(),
  /** 子进程 stdout，截断到 4096 字节。 */
  stdout: z.string().optional(),
  /** 子进程 stderr，截断到 4096 字节。 */
  stderr: z.string().optional(),
  /** 子进程退出码。 */
  exitCode: z.number().int().optional(),
  /** 从启动到结束的毫秒数。 */
  durationMs: z.number().int().nonnegative().optional(),
  /** 是否因超时被强制结束；为 `true` 时不含 `result`。 */
  timeout: z.boolean().optional(),
});

/** 脚本执行响应推导类型。 */
export type ScriptRunResult = z.infer<typeof scriptRunResultSchema>;

/** 保存已登记脚本文件；修订冲突由文件服务校验。 */
export const scriptFileSaveSchema = z.object({
  id: z.string(),
  content: z.string(),
  revision: z.string(),
});

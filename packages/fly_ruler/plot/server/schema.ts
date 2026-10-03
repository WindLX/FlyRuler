/**
 * `fr-plot` 服务端 HTTP 契约的唯一定义处：所有请求体校验、响应结构、产物关联与模板
 * 落盘相关的 Zod schema 与推导类型都集中在这里，供 `server/*` 与测试共同引用。
 *
 * 约定：前端共享类型仍是 `src/types/index.ts`，本模块只负责服务端边界的校验与
 * 「产物/模板」这类新增契约；两边字段必须保持同步。
 */
import { z } from "zod";
import { DEFAULT_MAX_POINTS, type FileMetadata } from "../src/types/index.ts";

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

/**
 * 读取 `input` 上可选的 `artifactRoots` 字段（每数据源产物根覆盖）。
 *
 * @param input 任意 JSON 值，通常是 `PlotView` 原始对象。
 * @returns 合法的 `Record<string, string>`；字段缺失或类型不符时返回空对象。
 */
export function parseArtifactRoots(input: unknown): ArtifactRoots {
  const parsed = artifactRootsCarrierSchema.safeParse(input);
  return parsed.success ? parsed.data.artifactRoots ?? {} : {};
}

// ── 数据查询契约（原 `server/data.ts` 内联 schema） ────────────────────────

/** `POST /api/data` 的请求体校验规则。 */
export const dataRequestSchema = z.object({
  /** 数据源相对路径，包含扩展名。 */
  filename: z.string().min(1),
  /** 目标批次号。 */
  batch_idx: z.number().int(),
  /** 要取出的列名，遵循 `category:path[index]` 契约。 */
  columns: z.array(z.string()).min(1),
  /** 可选时间窗起点（秒）。 */
  t_start: z.number().optional(),
  /** 可选时间窗终点（秒）。 */
  t_end: z.number().optional(),
  /** 降采样上限，省略时用 `DEFAULT_MAX_POINTS`。 */
  max_points: z.number().int().positive().optional(),
});

/** `POST /api/data` 请求体推导类型。 */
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
  /** 每条曲线的降采样上限，省略时由 `queryData` 回退到 `DEFAULT_MAX_POINTS`。 */
  maxPoints: z.number().int().positive().optional(),
});

/** `POST /api/series/query` 请求体推导类型。 */
export type SeriesQueryRequest = z.infer<typeof seriesQuerySchema>;

/** `POST /api/script/run` 的请求体校验规则。 */
export const scriptRunRequestSchema = z.object({
  /** 本地脚本路径。 */
  path: z.string().min(1),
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

// ── 视图契约（服务端镜像 + `artifactRoots`） ───────────────────────────────

/** 有限数（拒绝 `NaN`/`Infinity`）。 */
const finiteNumber = z.number().finite();

/**
 * `PlotView` 的服务端镜像：与 `src/types/view.ts` 的 `plotViewSchema` 同构，
 * 额外允许每数据源的产物根覆盖 `artifactRoots`。
 */
export const plotViewSchema = z.object({
  /** 视图版本，当前固定为 1。 */
  version: z.literal(1),
  /** 轨迹（数据源 + 批次）列表。 */
  runs: z.array(
    z.object({
      /** 数据源 id。 */
      sourceId: z.string().min(1),
      /** 批次号。 */
      batch: z.number().int(),
      /** 展示名。 */
      name: z.string(),
      /** 曲线颜色，`#RRGGBB`。 */
      color: z.string().regex(/^#[0-9a-fA-F]{6}$/),
      /** 时间轴变换。 */
      time: z.discriminatedUnion("origin", [
        z.object({ origin: z.literal("raw"), offset: finiteNumber }),
        z.object({ origin: z.literal("start"), offset: finiteNumber }),
        z.object({
          origin: z.literal("event"),
          eventTime: finiteNumber,
          offset: finiteNumber,
        }),
      ]),
    }),
  ),
  /** 图表面板列表。 */
  charts: z.array(
    z.object({
      /** 面板 id。 */
      id: z.string().min(1),
      /** 面板标题。 */
      title: z.string(),
      /** 网格列起点。 */
      x: z.number().int().nonnegative(),
      /** 网格行起点。 */
      y: z.number().int().nonnegative(),
      /** 网格宽度（4–12）。 */
      w: z.number().int().min(4).max(12),
      /** 网格高度（≥4）。 */
      h: z.number().int().min(4),
      /** 是否与其它面板联动缩放。 */
      linked: z.boolean().default(true),
      /** X 轴标签。 */
      xLabel: z.string().default("time (s)"),
      /** Y 轴标签。 */
      yLabel: z.string().default(""),
      /** Y 轴下限。 */
      yMin: finiteNumber.optional(),
      /** Y 轴上限。 */
      yMax: finiteNumber.optional(),
      /** 是否显示图例。 */
      legend: z.boolean().default(true),
      /** 曲线样式列表。 */
      curveStyles: z.array(
        z.object({
          /** 曲线键 `JSON [sourceId, batch, column]`。 */
          curveKey: z.string(),
          /** 别名。 */
          alias: z.string(),
          /** 颜色。 */
          color: z.string().regex(/^#[0-9a-fA-F]{6}$/),
          /** 线型。 */
          linePattern: z.enum(["solid", "dashed", "dotted"]),
          /** 线宽。 */
          lineWidth: finiteNumber.positive(),
          /** 是否可见。 */
          visible: z.boolean(),
        }),
      ),
      /** 缩放状态。 */
      viewState: z
        .object({
          zoomStartValue: finiteNumber.nullable().optional(),
          zoomEndValue: finiteNumber.nullable().optional(),
        })
        .optional(),
    }),
  ),
  /** 是否同步各面板缩放。 */
  syncCharts: z.boolean().default(true),
  /** 单曲线降采样上限。 */
  maxPoints: z.number().int().positive().default(DEFAULT_MAX_POINTS),
  /** 缺失引用的处理方式。 */
  missing: z.enum(["warn", "strict"]).default("warn"),
  /** 主题。 */
  theme: z.enum(["dark", "light"]).optional(),
  /** 左侧面板是否展开。 */
  leftPanelOpen: z.boolean().optional(),
  /** 右侧面板是否展开。 */
  rightPanelOpen: z.boolean().optional(),
  /** 每数据源的编译产物根目录覆盖，键为 `sourceId`。 */
  artifactRoots: z.record(z.string(), z.string()).optional(),
});

/** `PlotView` 的服务端推导类型（含可选 `artifactRoots`）。 */
export type PlotView = z.infer<typeof plotViewSchema>;

/** 每数据源产物根覆盖表。 */
export type ArtifactRoots = Record<string, string>;

/** 承载 `artifactRoots` 的最小 schema，用于从原始视图对象中取该可选字段。 */
const artifactRootsCarrierSchema = z.object({
  artifactRoots: z.record(z.string(), z.string()).optional(),
});

// ── 编译产物关联契约 ──────────────────────────────────────────────────────

/** 产物关联状态：命中 / 推断 / 未关联。 */
export const artifactStatusSchema = z.enum(["exact", "inferred", "unlinked"]);

/** 产物关联状态推导类型。 */
export type ArtifactStatus = z.infer<typeof artifactStatusSchema>;

/** 单个 IR 端口（字段名与 Rust `PortIr` 序列化结果保持一致）。 */
export const artifactPortSchema = z.object({
  /** 端口短名，例如 `position`。 */
  name: z.string(),
  /** 端口完整路径，例如 `Root::position`。 */
  path: z.string(),
  /** 各维长度。 */
  dim: z.array(z.number()).optional(),
  /** 数据类型字面量。 */
  dtype: z.string().optional(),
  /** 端口类别，保留 core 字面量（`input`/`output`/`state`/`dstate`/`param`/
   * `system_input`/`system_output`/`effect`）。 */
  kind: z.string().optional(),
  /** 描述。 */
  description: z.string().optional(),
  /** 单位。 */
  unit: z.string().optional(),
  /** 流形。 */
  manifold: z.string().optional(),
  /** 表示形式；现有 IR 未输出该字段，故通常缺省。 */
  representation: z.string().optional(),
  /** 参数默认值，结构随 IR 变化。 */
  default_value: z.unknown().optional(),
});

/** IR 端口推导类型。 */
export type ArtifactPort = z.infer<typeof artifactPortSchema>;

/** 单列到端口的匹配结果。 */
export const columnPortMatchSchema = z.object({
  /** 命中的端口完整路径。 */
  portPath: z.string(),
  /** 列名中的分量下标（`[i]` 里的 `i`，无下标时为空字符串）。 */
  component: z.string(),
  /** 匹配置信度：字段级命中为 `exact`，仅按类别唯一推断为 `inferred`。 */
  confidence: z.enum(["exact", "inferred"]),
});

/** 列到端口匹配结果推导类型。 */
export type ColumnPortMatch = z.infer<typeof columnPortMatchSchema>;

/** `GET /api/artifact/ports` 的响应体。 */
export const artifactPortsResponseSchema = z.object({
  /** 该产物声明的全部端口。 */
  ports: z.array(artifactPortSchema),
  /** 仅包含成功匹配的列，未匹配的列不出现该键。 */
  columns: z.record(z.string(), columnPortMatchSchema),
});

/** 端口响应推导类型。 */
export type ArtifactPortsResponse = z.infer<typeof artifactPortsResponseSchema>;

/**
 * `GET /api/artifact` 的响应体：记录与编译产物的关联结果。
 *
 * 未命中的字段整体省略（而不是写成 `null`），与前端 `ArtifactResolution` 的
 * 可选字段声明保持一致。
 */
export const artifactResolutionSchema = z.object({
  /** 关联状态。 */
  status: artifactStatusSchema,
  /** 生效的产物根目录；未找到时省略。 */
  root: z.string().optional(),
  /** 命中的程序（后端）manifest 路径；未命中时省略。 */
  manifestPath: z.string().optional(),
  /** 解析出的 system IR 路径；未读出时省略。 */
  systemIrPath: z.string().optional(),
  /** 程序 manifest 的 `key`（即产物后端键）。 */
  backendKey: z.string().optional(),
  /** 系统 manifest 的 `key`。 */
  systemKey: z.string().optional(),
  /** 过程中的非致命问题说明。 */
  warnings: z.array(z.string()),
});

/** 产物关联结果推导类型。 */
export type ArtifactResolution = z.infer<typeof artifactResolutionSchema>;

// ── 模板契约 ──────────────────────────────────────────────────────────────

/** 模板名；用于派生落盘 slug。 */
export const templateNameSchema = z.string().trim().min(1).max(120);

/** `PUT /api/templates` 的请求体：具名标题 + 仅视图内容。 */
export const templateSaveRequestSchema = z.object({
  /** 用户可读的模板名。 */
  name: templateNameSchema,
  /** 视图对象，落到磁盘前会经 `parsePlotView` 校验。 */
  view: z.unknown(),
});

/** 模板落盘文件的结构（只存视图，不存数据源绑定）。 */
export const templateFileSchema = z.object({
  /** 文件格式版本。 */
  version: z.literal(1),
  /** 模板名。 */
  name: z.string().min(1),
  /** 视图内容。 */
  view: plotViewSchema,
});

/** 模板文件推导类型。 */
export type TemplateFile = z.infer<typeof templateFileSchema>;

/** `GET /api/templates` 列表项，字段与前端 `TemplateSummary` 一致。 */
export const templateSummarySchema = z.object({
  /** 由模板名派生的落盘标识。 */
  slug: z.string(),
  /** 模板名。 */
  name: z.string(),
  /** 保存时间（ISO 8601 字符串）。 */
  savedAt: z.string(),
  /** 模板内的图表数量，供选择器展示。 */
  chartCount: z.number().int().nonnegative(),
});

/** 模板列表项推导类型。 */
export type TemplateSummary = z.infer<typeof templateSummarySchema>;

/** `GET /api/templates?slug=` 的单条模板响应：摘要 + 视图内容。 */
export const templateRecordSchema = templateSummarySchema.extend({
  /** 视图内容。 */
  view: plotViewSchema,
});

/** 单条模板推导类型。 */
export type TemplateRecord = z.infer<typeof templateRecordSchema>;

/** `GET /api/templates` 的响应体：模板摘要数组。 */
export const templateListSchema = z.array(templateSummarySchema);

/** `DELETE /api/templates` 的响应体。 */
export const templateDeleteResponseSchema = z.object({
  /** 固定为 `ok`，表示模板已删除或本就不存在。 */
  status: z.literal("ok"),
});

// ── 目录卡片契约 ──────────────────────────────────────────────────────────

/**
 * `/api/catalog` 与 `/api/files` 的条目：数据源摘要加上卡片头部字段。
 *
 * `metadata` 沿用前端 `FileMetadata`，其中 `compiled_model` 的字段已按
 * `CompiledModel.dump()` 的真实键提升到顶层。
 */
export type CatalogEntry = {
  /** 数据源 id，即相对数据目录的 Parquet 路径。 */
  id: string;
  /** 展示名，当前与 `id` 相同。 */
  name: string;
  /** 文件字节数。 */
  size: number;
  /** 同名 `<stem>_metadata.json` 的内容。 */
  metadata?: FileMetadata;
  /** 相对数据目录的 Parquet 路径（与 `id` 一致，便于卡片直接展示）。 */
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

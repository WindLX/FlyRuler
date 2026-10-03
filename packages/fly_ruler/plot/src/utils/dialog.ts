/**
 * 确认对话框的载荷约定与打开助手。
 *
 * 共享 UI 层的对话框只负责渲染，具体语义由各应用定义；这里集中一份 plot 的
 * 对话框种类、载荷字段与安全读取函数，避免 `AppShell` 与各面板各自解析 `unknown`。
 */
import type { DialogPayload } from '@ui'

/** 对话框种类：删除图表。 */
export const DIALOG_REMOVE_CHART = 'remove-chart'
/** 对话框种类：从图表移除单条曲线。 */
export const DIALOG_REMOVE_CURVE = 'remove-curve'
/** 对话框种类：删除已保存的模板。 */
export const DIALOG_REMOVE_TEMPLATE = 'remove-template'

/** 打开对话框所需的最小接口，便于测试时传入替身。 */
export interface DialogOpener {
  /** 打开一个指定种类的对话框。 */
  openDialog(kind: string, payload: DialogPayload): void
}

/**
 * 请求确认删除某张图表。
 *
 * @param ui 具备 `openDialog` 的界面 store。
 * @param chartId 图表 id。
 * @param title 图表标题，用于对话框正文。
 */
export function requestRemoveChart(ui: DialogOpener, chartId: string, title: string): void {
  ui.openDialog(DIALOG_REMOVE_CHART, { kind: DIALOG_REMOVE_CHART, chartId, title })
}

/**
 * 请求确认从图表移除某条曲线。
 *
 * @param ui 具备 `openDialog` 的界面 store。
 * @param chartId 图表 id。
 * @param curveKey 曲线唯一键。
 * @param label 曲线展示名，用于对话框正文。
 */
export function requestRemoveCurve(
  ui: DialogOpener,
  chartId: string,
  curveKey: string,
  label: string,
): void {
  ui.openDialog(DIALOG_REMOVE_CURVE, { kind: DIALOG_REMOVE_CURVE, chartId, curveKey, label })
}

/**
 * 请求确认删除某个模板。
 *
 * @param ui 具备 `openDialog` 的界面 store。
 * @param slug 模板文件键。
 * @param name 模板展示名。
 */
export function requestRemoveTemplate(ui: DialogOpener, slug: string, name: string): void {
  ui.openDialog(DIALOG_REMOVE_TEMPLATE, { kind: DIALOG_REMOVE_TEMPLATE, slug, name })
}

/**
 * 从对话框载荷里读取字符串字段。
 *
 * @param payload 当前对话框载荷，可能为 `null`。
 * @param field 字段名。
 * @returns 该字段的字符串值；字段缺失或类型不符时返回 `null`。
 */
function readString(payload: DialogPayload | null, field: string): string | null {
  const value = payload?.[field]
  return typeof value === 'string' ? value : null
}

/** 读取「删除图表」载荷里的图表 id。 */
export function dialogChartId(payload: DialogPayload | null): string | null {
  return readString(payload, 'chartId')
}

/** 读取「移除曲线」载荷里的曲线键。 */
export function dialogCurveKey(payload: DialogPayload | null): string | null {
  return readString(payload, 'curveKey')
}

/** 读取「删除模板」载荷里的模板键。 */
export function dialogSlug(payload: DialogPayload | null): string | null {
  return readString(payload, 'slug')
}

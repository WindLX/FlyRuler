import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import path from 'node:path'
import { z } from 'zod'

const workspaceSnapshotSchema = z.object({
  theme: z.enum(['dark', 'light']).optional(),
  leftPanelOpen: z.boolean().optional(),
  rightPanelOpen: z.boolean().optional(),
  basketOpen: z.boolean().optional(),
  loadedSourceIds: z.array(z.string()).default([]),
  activeSourceId: z.string().nullable().default(null),
  primaryBatchBySource: z.record(z.string(), z.number()).default({}),
  selectedBatchesBySource: z.record(z.string(), z.array(z.number())).default({}),
  charts: z
    .array(
      z.object({
        id: z.string(),
        title: z.string(),
        x: z.number(),
        y: z.number(),
        w: z.number(),
        h: z.number(),
        curveStyles: z.array(
          z.object({
            curveKey: z.string(),
            alias: z.string(),
            color: z.string(),
            linePattern: z.enum(['solid', 'dashed', 'dotted']),
            lineWidth: z.number(),
            visible: z.boolean(),
          }),
        ),
        viewState: z
          .object({
            zoomStart: z.number().optional(),
            zoomEnd: z.number().optional(),
            zoomStartValue: z.number().nullable().optional(),
            zoomEndValue: z.number().nullable().optional(),
          })
          .optional(),
      }),
    )
    .default([]),
  selectedChartId: z.string().nullable().default(null),
  syncCharts: z.boolean().default(false),
  basketCurveKeys: z.array(z.string()).default([]),
  queryWindow: z
    .object({
      start: z.number(),
      end: z.number(),
    })
    .nullable()
    .default(null),
  maxPoints: z.number().default(1600),
})

export type WorkspaceSnapshot = z.infer<typeof workspaceSnapshotSchema>

export function createWorkspaceStore(rootDir: string, dataDir: string) {
  const stateDir = path.join(rootDir, '.runtime', 'workspaces')
  const workspaceId = createHash('sha1').update(dataDir).digest('hex').slice(0, 12)
  const workspacePath = path.join(stateDir, `${workspaceId}.json`)

  async function load(): Promise<WorkspaceSnapshot | null> {
    try {
      const raw = await readFile(workspacePath, 'utf8')
      return workspaceSnapshotSchema.parse(JSON.parse(raw))
    } catch (error) {
      if (isMissingFile(error)) {
        return null
      }
      throw error
    }
  }

  async function save(snapshot: unknown): Promise<WorkspaceSnapshot> {
    const parsed = workspaceSnapshotSchema.parse(snapshot)
    await mkdir(stateDir, { recursive: true })
    await writeFile(workspacePath, `${JSON.stringify(parsed, null, 2)}\n`, 'utf8')
    return parsed
  }

  return {
    workspacePath,
    load,
    save,
  }
}

function isMissingFile(error: unknown): error is NodeJS.ErrnoException {
  return typeof error === 'object' && error !== null && 'code' in error && error.code === 'ENOENT'
}

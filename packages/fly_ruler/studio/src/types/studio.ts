import type { PlotView } from './index.ts'
import type { SystemData } from '../../server/model_schema.ts'

/** 用户明确添加的文件或目录，id 跨会话保持稳定。 */
export interface ResourceRoot {
  id: string
  path: string
  kind: 'file' | 'directory'
}
export type ResourceKind = 'data' | 'script' | 'model'
export interface StudioResource {
  id: string
  rootId: string
  path: string
  relativePath: string
  name: string
  kind: ResourceKind
  missing: boolean
}
export interface ResourceCatalog {
  roots: ResourceRoot[]
  resources: StudioResource[]
}
export interface DirectoryListing {
  path: string
  parent: string
  entries: { name: string; path: string; kind: 'file' | 'directory' }[]
  recent: string[]
}
interface DocumentBase {
  id: string
  title: string
}
export interface PlotDocument extends DocumentBase {
  kind: 'plot'
  view: PlotView
  scriptId?: string
  dirty: boolean
}
export interface ModelDocument extends DocumentBase {
  kind: 'model'
  resourceId: string
  identity?: string
  pathStack: string[]
  selectedPortPath?: string
  selectedNodeId?: string
  viewport?: { x: number; y: number; zoom: number }
}
export interface ScriptDocument extends DocumentBase {
  kind: 'script'
  resourceId: string
}
export type StudioDocument = PlotDocument | ModelDocument | ScriptDocument
export interface StudioWorkspace {
  version: 1
  roots: ResourceRoot[]
  /** 相对根的位置与稳定身份一同保存，搬移目录后仍能恢复文档引用。 */
  resources: Pick<StudioResource, 'id' | 'rootId' | 'relativePath' | 'kind' | 'name'>[]
  documents: StudioDocument[]
  layout: Record<string, unknown> | null
  activeDocumentId: string | null
}
export interface ModelSnapshot {
  resourceId: string
  identity: string
  manifestPath: string
  system: SystemData
}

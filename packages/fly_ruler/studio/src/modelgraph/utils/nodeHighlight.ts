// 本文件职责：Graph 画布节点高亮的对外入口。实现已抽到共享 UI 层，让 Graph 的流程图节点与
// Plot 的图表卡共用同一套强调色层级；这里保留原路径与原名，原有调用点与前端测试无需改动。

export {
  HIGHLIGHT_PRIMARY as NODE_HIGHLIGHT_PRIMARY,
  HIGHLIGHT_RELATED as NODE_HIGHLIGHT_RELATED,
  highlightClass as nodeHighlightClass,
} from '@ui/utils/highlight.ts'

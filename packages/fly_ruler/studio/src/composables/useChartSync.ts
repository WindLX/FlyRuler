/** Link cursor values, not pixel positions or y axes. Zoom linking lives in chartStore. */
import { onBeforeUnmount, watch } from 'vue'
import type { Ref } from 'vue'
import type { EChartsType } from 'echarts/core'
import { currentDocumentStoreId } from './documentContext'

interface ChartHandle {
  chart?: EChartsType
}
interface PointerEvent {
  axesInfo?: { axisDim: string; value: number }[]
}
const membersByDocument = new Map<string, Map<EChartsType, () => boolean>>()
export function useChartSync(chartRef: Ref<ChartHandle | undefined>, enabled: () => boolean) {
  const documentId = currentDocumentStoreId()
  const members = membersByDocument.get(documentId) ?? new Map<EChartsType, () => boolean>()
  membersByDocument.set(documentId, members)
  let dispose: (() => void) | undefined
  watch(
    () => chartRef.value?.chart,
    (instance) => {
      dispose?.()
      if (!instance) return
      members.set(instance, enabled)
      const pointer = (payload: unknown) => {
        const event = payload as PointerEvent
        if (!enabled()) return
        const value = event.axesInfo?.find((axis) => axis.axisDim === 'x')?.value
        if (value === undefined) return
        for (const [other, active] of members) {
          if (other === instance || !active()) continue
          const x = other.convertToPixel({ xAxisIndex: 0 }, value)
          other.dispatchAction(
            { type: 'updateAxisPointer', x, y: other.getHeight() / 2 },
            { silent: true },
          )
        }
      }
      instance.on('updateAxisPointer', pointer)
      dispose = () => {
        instance.off('updateAxisPointer', pointer)
        members.delete(instance)
      }
    },
    { immediate: true },
  )
  onBeforeUnmount(() => {
    dispose?.()
    if (members.size === 0) membersByDocument.delete(documentId)
  })
}

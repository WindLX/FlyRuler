import { onBeforeUnmount, ref } from 'vue'

import { useCatalogStore } from '@/stores/catalogStore'
import { useUiStore } from '@/stores/uiStore'

const INITIAL_RETRY_MS = 1000
const MAX_RETRY_MS = 30000

export function useCatalogSync() {
    const catalogStore = useCatalogStore()
    const uiStore = useUiStore()

    const connected = ref(false)
    let eventSource: EventSource | null = null
    let retryDelay = INITIAL_RETRY_MS
    let reconnectTimer: number | null = null

    function connect() {
        if (eventSource) {
            eventSource.close()
            eventSource = null
        }

        eventSource = new EventSource('/api/events')

        eventSource.onopen = () => {
            connected.value = true
            retryDelay = INITIAL_RETRY_MS
        }

        eventSource.onmessage = async (event) => {
            try {
                const payload = JSON.parse(event.data) as { type: string }
                if (payload.type === 'catalogChanged') {
                    await catalogStore.loadCatalog()
                    if (catalogStore.activeSourceId) {
                        await catalogStore.reloadSource(catalogStore.activeSourceId).catch(() => {
                            // ignore refresh errors for individual sources
                        })
                    }
                    uiStore.pushToast({
                        title: '数据已更新',
                        description: '检测到新数据文件，目录已自动刷新',
                        tone: 'info',
                    })
                }
            } catch {
                // ignore malformed events
            }
        }

        eventSource.onerror = () => {
            connected.value = false
            eventSource?.close()
            eventSource = null

            reconnectTimer = window.setTimeout(() => {
                reconnectTimer = null
                connect()
            }, retryDelay)

            retryDelay = Math.min(retryDelay * 2, MAX_RETRY_MS)
        }
    }

    function disconnect() {
        if (reconnectTimer !== null) {
            window.clearTimeout(reconnectTimer)
            reconnectTimer = null
        }
        eventSource?.close()
        eventSource = null
        connected.value = false
    }

    connect()

    onBeforeUnmount(() => {
        disconnect()
    })

    return {
        connected,
    }
}

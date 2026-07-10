import { onBeforeUnmount, ref } from 'vue'

import { useCatalogStore } from '@/stores/catalogStore'
import { useSeriesStore } from '@/stores/seriesStore'

const INITIAL_RETRY_MS = 1000
const MAX_RETRY_MS = 30000

type LiveMessage =
  | { type: 'schema'; source_id: string }
  | { type: 'append'; source_id: string; rows: Array<Record<string, unknown>> }
  | { type: 'reset'; source_id: string }
  | { type: 'status'; source_id: string; ended?: boolean }
  | { type: 'error'; message: string }

function liveWebSocketUrl() {
  const protocol = globalThis.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${protocol}//${globalThis.location.host}/api/live/ws`
}

export function useLiveSync() {
  const catalogStore = useCatalogStore()
  const seriesStore = useSeriesStore()
  const connected = ref(false)
  let socket: WebSocket | null = null
  let retryDelay = INITIAL_RETRY_MS
  let reconnectTimer: number | null = null

  function connect() {
    socket?.close()
    socket = new WebSocket(liveWebSocketUrl())

    socket.onopen = () => {
      connected.value = true
      retryDelay = INITIAL_RETRY_MS
      socket?.send(JSON.stringify({ type: 'subscribe' }))
    }

    socket.onmessage = async (event) => {
      const payload = JSON.parse(String(event.data)) as LiveMessage
      if (payload.type === 'schema') {
        await catalogStore.loadCatalog()
        if (catalogStore.activeSourceId === payload.source_id) {
          await catalogStore.reloadSource(payload.source_id).catch(() => {
            // ignore stale live source during reconnect
          })
        }
        return
      }
      if (payload.type === 'append') {
        seriesStore.appendLiveRows(payload.source_id, payload.rows)
        return
      }
      if (payload.type === 'reset') {
        seriesStore.invalidateCache()
      }
    }

    socket.onerror = () => {
      socket?.close()
    }

    socket.onclose = () => {
      connected.value = false
      socket = null
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null
        connect()
      }, retryDelay)
      retryDelay = Math.min(retryDelay * 2, MAX_RETRY_MS)
    }
  }

  function disconnect() {
    if (reconnectTimer !== null) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    socket?.close()
    socket = null
    connected.value = false
  }

  connect()

  onBeforeUnmount(() => {
    disconnect()
  })

  return { connected }
}

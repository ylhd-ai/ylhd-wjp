import { ref, onUnmounted } from 'vue'

/**
 * 通用 SSE composable — 连接服务端推送事件流，自动重连。
 * @param {string} url SSE 端点路径（不含 baseURL）
 * @param {object} opts
 * @param {Function} opts.onMessage 收到消息回调 (data: object) => void
 * @param {Function} [opts.onError] 连接错误回调
 * @param {number} [opts.reconnectMs=5000] 重连间隔毫秒
 * @returns {{ connected, close }} connected ref + 手动关闭函数
 */
export function useSSE(url, opts = {}) {
  const { onMessage, onError, reconnectMs = 5000 } = opts
  const connected = ref(false)
  let es = null
  let reconnectTimer = null

  function connect() {
    const token = localStorage.getItem('token')
    // 拼接完整 URL 并带上 token 作为查询参数（EventSource 不支持自定义头）
    const fullUrl = `${window.location.origin}/api${url}?token=${encodeURIComponent(token || '')}`
    es = new EventSource(fullUrl)

    es.onopen = () => { connected.value = true }

    es.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        onMessage(data)
      } catch { /* 忽略解析失败 */ }
    }

    es.onerror = () => {
      connected.value = false
      es.close()
      if (onError) onError()
      scheduleReconnect()
    }
  }

  function scheduleReconnect() {
    if (reconnectTimer) return
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null
      connect()
    }, reconnectMs)
  }

  function close() {
    if (reconnectTimer) { clearTimeout(reconnectTimer); reconnectTimer = null }
    if (es) { es.close(); es = null }
    connected.value = false
  }

  connect()
  onUnmounted(close)

  return { connected, close }
}

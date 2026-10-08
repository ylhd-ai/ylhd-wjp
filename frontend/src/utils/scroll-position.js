import { nextTick } from 'vue'

const ROUTE_SCROLL_STORAGE_PREFIX = 'damo:route-scroll:'

function defaultStorage() {
  return typeof window === 'undefined' ? null : window.sessionStorage
}

function scheduleAfterRender(callback) {
  if (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
    window.requestAnimationFrame(callback)
    return
  }
  setTimeout(callback, 0)
}

export function getLayoutScrollContainer(root = typeof document === 'undefined' ? null : document) {
  return root?.querySelector?.('.page-scroll-frame__body')
    || root?.querySelector?.('.app-content-scroll')
    || root?.querySelector?.('.app-main > .n-layout-scroll-container')
    || root?.querySelector?.('.n-layout-scroll-container')
    || null
}

export async function runWithPreservedScroll(refresh, options = {}) {
  const container = options.container || getLayoutScrollContainer()
  const position = container ? { top: container.scrollTop, left: container.scrollLeft } : null

  try {
    return await refresh()
  } finally {
    if (!container || !position) return
    await nextTick()
    await new Promise(resolve => (options.schedule || scheduleAfterRender)(resolve))
    container.scrollTop = position.top
    container.scrollLeft = position.left
  }
}

export function saveRouteScrollPosition(path, position, storage = defaultStorage()) {
  if (!storage || !position) return
  storage.setItem(`${ROUTE_SCROLL_STORAGE_PREFIX}${path}`, JSON.stringify({
    top: Number(position.top) || 0,
    left: Number(position.left) || 0,
  }))
}

export function getRouteScrollPosition(path, storage = defaultStorage()) {
  if (!storage) return null
  try {
    const position = JSON.parse(storage.getItem(`${ROUTE_SCROLL_STORAGE_PREFIX}${path}`) || 'null')
    if (!position || !Number.isFinite(position.top) || !Number.isFinite(position.left)) return null
    return position
  } catch {
    return null
  }
}

export function restoreRouteScrollPosition(path, options = {}) {
  const storage = options.storage || defaultStorage()
  const container = options.container || getLayoutScrollContainer()
  const position = getRouteScrollPosition(path, storage)
  if (!container || !position) return () => {}

  let observer = null
  let disposed = false
  let restoreAttempts = 0
  const maxRestoreAttempts = 24
  const restore = () => {
    if (disposed) return
    restoreAttempts += 1
    container.scrollTop = position.top
    container.scrollLeft = position.left
    if (container.scrollTop === position.top && container.scrollLeft === position.left) observer?.disconnect()
    if (restoreAttempts < maxRestoreAttempts) (options.schedule || scheduleAfterRender)(restore)
  }

  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(restore)
    observer.observe(container)
  }
  if (typeof window !== 'undefined') window.addEventListener('load', restore, { once: true })
  ;(options.schedule || scheduleAfterRender)(restore)
  return () => {
    disposed = true
    observer?.disconnect()
    if (typeof window !== 'undefined') window.removeEventListener('load', restore)
  }
}

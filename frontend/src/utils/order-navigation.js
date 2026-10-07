const allowedReturnPaths = new Set([
  '/orders',
  '/my-tasks',
  '/transition-history',
])

export function buildReturnPath(path, query = {}) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') {
      params.set(key, String(value))
    }
  }
  const search = params.toString()
  return search ? `${path}?${search}` : path
}

export function orderDetailLocation(orderId, returnTo) {
  return {
    name: 'OrderDetail',
    params: { id: orderId },
    query: { return_to: resolveOrderDetailReturnTo(returnTo) },
  }
}

export function orderListReturnPath({ filterType, statusFilter, stageNodeFilter, stageScope, search, nodeFilter, stageFilter, handlerFilter, page, pageSize }) {
  return buildReturnPath('/orders', {
    filter_type: filterType,
    status: statusFilter,
    search,
    node: nodeFilter,
    stage: stageFilter,
    stage_node: stageNodeFilter,
    stage_scope: stageScope,
    handler: handlerFilter,
    page,
    page_size: pageSize,
  })
}

export function resolveOrderDetailReturnTo(returnTo) {
  if (typeof returnTo !== 'string' || !returnTo.startsWith('/') || returnTo.startsWith('//')) {
    return '/orders'
  }
  const target = new URL(returnTo, 'http://internal')
  if (!allowedReturnPaths.has(target.pathname)) return '/orders'
  return target.pathname + target.search
}

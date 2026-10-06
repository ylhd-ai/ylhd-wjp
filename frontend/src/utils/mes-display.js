export function buildMesRoutePoints(detail) {
  return (detail?.procedures || []).map((procedure) => ({
    order: procedure.order,
    name: procedure.name,
    status: procedure.status,
  }))
}

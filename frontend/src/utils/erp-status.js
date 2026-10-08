export const PRODUCTION_PLAN_SATISFIED_STATUS_CODES = new Set(['4', '6'])

export function isProductionPlanStatusSatisfied(status) {
  return PRODUCTION_PLAN_SATISFIED_STATUS_CODES.has(String(status ?? '').trim())
}

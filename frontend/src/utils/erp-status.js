export const PRODUCTION_PLAN_UNSATISFIED_STATUS_CODES = new Set(['2', '计划确认'])

export function isProductionPlanStatusSatisfied(status) {
  const normalized = String(status ?? '').trim()
  return Boolean(normalized) && !PRODUCTION_PLAN_UNSATISFIED_STATUS_CODES.has(normalized)
}

export const nodeLabels = {
  1: '客户下单',
  2: '下ERP订单',
  3: '订单评审',
  4: '采购订单申请',
  5: '出货申请',
  6: '出货财务复核',
}

export { phaseLabels, stageLabels } from './workflow-stages'

export const filterTypeMap = {
  pending_tasks: { label: '当前待处理' },
  today_new:       { label: '今日新增' },
  in_progress:     { label: '进行中' },
  paused:          { label: '已暂停' },
  today_completed: { label: '今日已结案' },
  abnormal:        { label: '异常订单' },
  week_completed:  { label: '本周完成' },
  month_completed: { label: '本月完成' },
  month_new: { label: '本月新增' },
  delivery_risk: { label: '交期风险' },
  stage_overdue: { label: '节点超时' },
}

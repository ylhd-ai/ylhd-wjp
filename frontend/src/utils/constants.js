export const nodeLabels = {
  1: '客户下单',
  2: '下ERP订单',
  3: '订单评审',
  4: '采购订单申请',
  5: '出货申请',
  6: '出货财务复核',
}

export const filterTypeMap = {
  pending_approval: { label: '待审批' },
  today_new:       { label: '今日新增' },
  in_progress:     { label: '进行中' },
  abnormal:        { label: '异常订单' },
  week_completed:  { label: '本周完成' },
  month_completed: { label: '本月完成' },
}

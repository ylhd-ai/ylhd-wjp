export const nodeLabels = {
  1: '订单初审',
  2: '技术评审',
  3: '生产排期',
  4: '生产执行',
  5: '质检验收',
  6: '尾款结清',
}

export const filterTypeMap = {
  pending_approval: { label: '待审批' },
  today_new:       { label: '今日新增' },
  in_progress:     { label: '进行中' },
  abnormal:        { label: '异常订单' },
  week_completed:  { label: '本周完成' },
  month_completed: { label: '本月完成' },
}

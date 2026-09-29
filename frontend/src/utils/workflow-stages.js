export const phaseLabels = {
  1: '询案阶段',
  2: '立项开发阶段',
  3: 'PMC 阶段',
  4: '生产阶段',
  5: '出货阶段',
  6: '结案完成阶段',
}

export const workflowStages = [
  { code: 'inquiry_start', label: '询案发起', phaseId: 1 },
  { code: 'bom_supplement', label: '可行性评估与报价 BOM 补充', phaseId: 1 },
  { code: 'finance_reference_price', label: '财务参考价确认', phaseId: 1 },
  { code: 'final_price_confirm', label: '客户报价确认', phaseId: 1 },
  { code: 'product_drawing', label: '图纸输出', phaseId: 1 },
  { code: 'contract_confirm', label: '合同评审', phaseId: 1 },
  { code: 'customer_order', label: '客户订单确认', phaseId: 1 },
  { code: 'project_form_submit', label: '立项申请提交', phaseId: 2 },
  { code: 'project_form_supplement', label: '补充立项号', phaseId: 2 },
  { code: 'product_bom_created', label: '产品 BOM 创建', phaseId: 2 },
  { code: 'project_materials_complete', label: '立项资料齐套', phaseId: 2 },
  { code: 'erp_order_submitted', label: 'ERP 订单提交', phaseId: 3 },
  { code: 'erp_order_reviewed', label: 'ERP 订单审核通过', phaseId: 3, statusSource: 'erp' },
  { code: 'pmc_calculation_complete', label: 'MRP 运算完成', phaseId: 3, statusSource: 'erp' },
  { code: 'plan_order_approved', label: '计划订单下推', phaseId: 3 },
  { code: 'material_kitting_confirmed', label: '物料齐套情况', phaseId: 3 },
  { code: 'pmc_production_plan_released', label: '生产计划下达', phaseId: 3 },
  { code: 'material_preparation', label: '备料', phaseId: 3 },
  { code: 'material_picking', label: '领料', phaseId: 4 },
  { code: 'product_manufacturing', label: '生产制造', phaseId: 4 },
  { code: 'fqc_sampling', label: '成品抽检', phaseId: 4 },
  { code: 'inner_packaging', label: '内包装', phaseId: 4 },
  { code: 'finished_goods_stored', label: '成品入库', phaseId: 4 },
  { code: 'outer_packaging', label: '外包装', phaseId: 5 },
  { code: 'shipment_application', label: '发货申请', phaseId: 5 },
  { code: 'shipment_finance_review', label: '发货财务审核', phaseId: 5 },
  { code: 'oqc_sampling', label: '出货检验', phaseId: 5 },
  { code: 'finished_goods_shipped', label: '发货完成', phaseId: 5 },
  { code: 'case_closed', label: '结案归档', phaseId: 6, statusSource: 'system' },
]

export const stageLabels = Object.fromEntries(
  workflowStages.map(({ code, label }) => [code, label]),
)

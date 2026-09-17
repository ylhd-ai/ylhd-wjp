import { describe, expect, it } from 'vitest'
import { buildContinuousStages, flowCompletionMessage } from '../components/ContinuousFlow.vue'
import listSource from '../pages/OrderListPage.vue?raw'

describe('continuous order flow', () => {
  it('uses the prototype list header, filter bar, and card table', () => {
    expect(listSource).toContain('order-list-page')
    expect(listSource).not.toContain('新建询案')
    expect(listSource).toContain('filter-bar')
  })
  it('shows the confirmed six-phase flow without approval nodes', () => {
    const stages = buildContinuousStages('bom_supplement')

    expect(stages.map(stage => stage.code)).toEqual([
      'inquiry_start', 'bom_supplement', 'finance_reference_price', 'final_price_confirm', 'product_drawing', 'contract_confirm', 'customer_order',
      'project_form_submit', 'project_form_supplement', 'product_bom_created', 'project_materials_complete',
      'erp_order_submitted', 'erp_order_reviewed', 'pmc_calculation_complete', 'plan_order_approved', 'supply_orders_released', 'material_kitting_confirmed', 'pmc_production_plan_released',
      'material_picking', 'product_manufacturing', 'wip_inspection', 'fqc_sampling', 'inner_packaging', 'finished_goods_stored', 'outer_packaging',
      'shipment_application', 'shipment_finance_review', 'oqc_sampling', 'finished_goods_shipped', 'case_closed',
    ])
    expect(stages.find(stage => stage.code === 'bom_supplement')).toMatchObject({ phase: '询案阶段', status: 'current' })
    expect(stages.find(stage => stage.code === 'erp_order_reviewed')).toMatchObject({ statusSource: 'erp_placeholder' })
  })

  it('states the destination after a material stage is completed', () => {
    expect(flowCompletionMessage('报价BOM补充', '确认最终价格')).toBe('已从“报价BOM补充”流转至“确认最终价格”')
  })
})

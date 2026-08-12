import { describe, expect, it } from 'vitest'
import { buildContinuousStages, flowCompletionMessage } from '../components/ContinuousFlow.vue'

describe('continuous inquiry flow', () => {
  it('inserts material stages between the six approval nodes', () => {
    const stages = buildContinuousStages('bom_supplement')

    expect(stages.map(stage => stage.code)).toEqual([
      'inquiry_start', 'bom_supplement', 'final_price_confirm', 'drawing_email_upload',
      'drawing_confirm', 'contract_upload', 'customer_order', 'project_form_submit', 'project_form_supplement',
      'rd_material_confirm', 'erp_order', 'order_review', 'purchase_request',
      'shipment_request', 'shipment_finance_review',
    ])
    expect(stages.find(stage => stage.code === 'bom_supplement')).toMatchObject({ kind: 'material', status: 'current' })
    expect(stages.find(stage => stage.code === 'customer_order')).toMatchObject({ kind: 'approval' })
  })

  it('states the destination after a material stage is completed', () => {
    expect(flowCompletionMessage('报价BOM补充', '确认最终价格')).toBe('已从“报价BOM补充”流转至“确认最终价格”')
  })
})

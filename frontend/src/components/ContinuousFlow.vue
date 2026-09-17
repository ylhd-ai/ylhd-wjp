<template>
  <div class="continuous-flow" aria-label="订单连续流转">
    <section v-for="phase in groupedStages" :key="phase.name" class="phase">
      <div class="phase-name">{{ phase.name }}</div>
      <div class="phase-stages">
        <div v-for="stage in phase.stages" :key="stage.code" :class="['stage', stage.status]">
          <strong>{{ stage.label }}</strong>
          <small>{{ stage.status === 'current' ? '当前待处理' : stage.status === 'completed' ? '已完成' : stage.statusSource === 'erp_placeholder' ? 'ERP 占位' : '未到达' }}</small>
        </div>
      </div>
    </section>
  </div>
</template>

<script>
const definitions = [
  ['inquiry_start', '询案发起', '询案阶段'], ['bom_supplement', '项目可行性评估/报价 BOM 补充', '询案阶段'], ['finance_reference_price', '财务提供参考报价', '询案阶段'], ['final_price_confirm', '客户确认报价', '询案阶段'], ['product_drawing', '产品出图', '询案阶段'], ['contract_confirm', '合同确认', '询案阶段'], ['customer_order', '客户下单', '询案阶段'],
  ['project_form_submit', '提交立项单', '立项开发阶段'], ['project_form_supplement', '补充立项单', '立项开发阶段'], ['product_bom_created', '产品 BOM 建立', '立项开发阶段'], ['project_materials_complete', '产品立项资料已全部完善', '立项开发阶段'],
  ['erp_order_submitted', '已提交 ERP 订单', 'PMC 阶段'], ['erp_order_reviewed', 'ERP 订单已审核通过', 'PMC 阶段', 'erp_placeholder'], ['pmc_calculation_complete', 'PMC 运算完成', 'PMC 阶段', 'erp_placeholder'], ['plan_order_approved', '审批下推计划订单完成', 'PMC 阶段'], ['supply_orders_released', '采购/委外/自制单下发', 'PMC 阶段', 'erp_placeholder'], ['material_kitting_confirmed', '物料齐套确认', 'PMC 阶段'], ['pmc_production_plan_released', 'PMC 生产计划已下发', 'PMC 阶段'],
  ['material_picking', '物料领料', '生产阶段'], ['product_manufacturing', '产品制造', '生产阶段'], ['wip_inspection', '在制品检验', '生产阶段'], ['fqc_sampling', 'FQC 抽检', '生产阶段'], ['inner_packaging', '产品内包装', '生产阶段'], ['finished_goods_stored', '成品入库', '生产阶段'], ['outer_packaging', '产品外包装', '生产阶段'],
  ['shipment_application', '出货申请', '出货阶段'], ['shipment_finance_review', '出货申请财务复核', '出货阶段'], ['oqc_sampling', 'OQC 抽检', '出货阶段'], ['finished_goods_shipped', '成品发货', '出货阶段'], ['case_closed', '结案完成', '结案完成阶段'],
]

export function buildContinuousStages(currentCode) {
  const currentIndex = definitions.findIndex(([code]) => code === currentCode)
  return definitions.map(([code, label, phase, statusSource = 'manual'], index) => ({
    code, label, phase, statusSource,
    status: currentIndex < 0 ? 'pending' : (index < currentIndex ? 'completed' : (index === currentIndex ? 'current' : 'pending')),
  }))
}

export function flowCompletionMessage(fromName, toName) {
  return `已从“${fromName}”流转至“${toName}”`
}
</script>

<script setup>
import { computed } from 'vue'
const props = defineProps({ currentStageCode: { type: String, default: '' } })
const groupedStages = computed(() => {
  const groups = new Map()
  for (const stage of buildContinuousStages(props.currentStageCode)) {
    if (!groups.has(stage.phase)) groups.set(stage.phase, [])
    groups.get(stage.phase).push(stage)
  }
  return [...groups].map(([name, stages]) => ({ name, stages }))
})
</script>

<style scoped>
.continuous-flow { display: grid; gap: 12px; }
.phase { padding: 12px; border: 1px solid #e2e8f0; border-radius: 8px; }
.phase-name { color: #334155; font-weight: 700; margin-bottom: 8px; }
.phase-stages { display: flex; gap: 8px; overflow-x: auto; }
.stage { min-width: 150px; padding: 9px 10px; border: 1px solid #d7deea; border-radius: 6px; background: #fff; }
.stage.completed { background: #f0fdf4; border-color: #86efac; }.stage.current { background: #eff6ff; border: 2px solid #2080f0; }
strong, small { display: block; white-space: nowrap; } small { color: #64748b; margin-top: 3px; }
</style>

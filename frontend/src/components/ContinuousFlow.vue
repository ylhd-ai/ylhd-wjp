<template>
  <div class="continuous-flow" aria-label="连续流转流程">
    <div v-for="(stage, index) in stages" :key="stage.code" class="continuous-stage-wrap">
      <div :class="['continuous-stage', stage.kind, stage.status]">
        <span class="stage-number">{{ index + 1 }}</span>
        <span><strong>{{ stage.label }}</strong><small>{{ stage.status === 'current' ? '当前待处理' : (stage.status === 'completed' ? '已完成' : (stage.kind === 'approval' ? '审批节点' : '待流转')) }}</small></span>
      </div>
      <span v-if="index < stages.length - 1" class="continuous-arrow">→</span>
    </div>
  </div>
</template>

<script>
const definitions = [
  ['inquiry_start', '询案发起', 'material'], ['bom_supplement', '报价BOM补充', 'material'], ['finance_reference_price', '财务已给出参考价', 'material'],
  ['final_price_confirm', '客户已确认价格', 'material'], ['drawing_email_upload', '出图邮件上传', 'material'],
  ['drawing_confirm', '确认出图', 'material'], ['contract_upload', '合同上传', 'material'], ['customer_order', '客户下单', 'approval'],
  ['project_form_submit', '立项单提交', 'material'], ['project_form_supplement', '补充立项单', 'material'],
  ['rd_material_confirm', '研发资料确认', 'material'], ['erp_order', '下ERP订单', 'approval'],
  ['order_review', '订单评审', 'approval'], ['purchase_request', '采购订单申请', 'approval'],
  ['shipment_request', '出货申请', 'approval'], ['shipment_finance_review', '出货财务复核', 'approval'],
]

export function buildContinuousStages(currentCode) {
  const currentIndex = definitions.findIndex(([code]) => code === currentCode)
  return definitions.map(([code, label, kind], index) => ({
    code, label, kind,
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
const stages = computed(() => buildContinuousStages(props.currentStageCode))
</script>

<style scoped>
.continuous-flow { display: flex; gap: 8px; align-items: center; overflow-x: auto; padding: 4px 0 10px; }
.continuous-stage-wrap { display: flex; align-items: center; gap: 8px; }
.continuous-stage { min-width: 142px; padding: 10px; border: 1px solid #d7deea; border-radius: 6px; display: flex; gap: 8px; background: #fff; }
.continuous-stage.material { border-style: dashed; }
.continuous-stage.completed { background: #f0fdf4; border-color: #86efac; }
.continuous-stage.current { background: #eff6ff; border: 2px solid #2080f0; }
.stage-number { width: 22px; height: 22px; display: inline-flex; align-items: center; justify-content: center; border-radius: 50%; color: #fff; background: #94a3b8; flex: 0 0 auto; }
.current .stage-number { background: #2080f0; }.completed .stage-number { background: #18a058; }
strong, small { display: block; white-space: nowrap; } small { color: #64748b; margin-top: 3px; }.continuous-arrow { color: #64748b; }
</style>

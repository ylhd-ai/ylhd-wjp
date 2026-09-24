<template>
  <div class="continuous-flow" aria-label="订单连续流转">
    <section v-for="phase in groupedStages" :key="phase.name" class="phase">
      <div class="phase-name">{{ phase.name }}</div>
      <div class="phase-stages">
        <div v-for="stage in phase.stages" :key="stage.code" :class="['stage', stage.status]">
          <strong>{{ stage.label }}</strong>
          <small>{{ stage.status === 'current' ? '当前待处理' : stage.status === 'completed' ? '已完成' : '未到达' }}</small>
        </div>
      </div>
    </section>
  </div>
</template>

<script>
import { phaseLabels, workflowStages } from '../utils/workflow-stages'

export function buildContinuousStages(currentCode) {
  const currentIndex = workflowStages.findIndex(stage => stage.code === currentCode)
  return workflowStages.map((stage, index) => ({
    ...stage,
    phase: phaseLabels[stage.phaseId],
    statusSource: stage.statusSource || 'manual',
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

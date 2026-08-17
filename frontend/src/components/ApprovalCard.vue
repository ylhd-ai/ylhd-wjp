<template>
  <n-card :class="{ 'timeout-card': isTimeout }" hoverable @click="$emit('click')">
    <n-space justify="space-between">
      <n-text strong>{{ order.inquiry_no || '暂无询案号' }}</n-text>
      <n-tag :type="isTimeout ? 'error' : 'warning'">{{ isTimeout ? '超时' : '待审批' }}</n-tag>
    </n-space>
    <n-text depth="3">{{ order.customer_name }} · {{ formatAmount(order.amount) }} · 节点 {{ order.current_node_id }} · 等待 {{ waitMinutes }} 分钟</n-text>
  </n-card>
</template>
<script setup>
import { computed } from 'vue'
import { NCard, NSpace, NText, NTag } from 'naive-ui'
const props = defineProps({ order: Object, waitMinutes: { type: Number, default: 0 } })
defineEmits(['click'])
const isTimeout = computed(() => props.waitMinutes > 30)
function formatAmount(v) { return (v || 0).toLocaleString() }
</script>
<style scoped>
.timeout-card { border: 1px solid var(--n-error-color); background: var(--n-error-color-suppl); }
</style>

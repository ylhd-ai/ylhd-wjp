<template>
  <n-card :title="'订单 #' + (order?.order_no || id)">
    <n-spin :show="loading">
      <n-descriptions v-if="order" bordered :column="2">
        <n-descriptions-item label="订单编号">{{ order.order_no }}</n-descriptions-item>
        <n-descriptions-item label="客户">{{ order.customer_name }}</n-descriptions-item>
        <n-descriptions-item label="产品">{{ order.product_desc || '-' }}</n-descriptions-item>
        <n-descriptions-item label="金额">{{ (order.amount || 0).toLocaleString() }}</n-descriptions-item>
        <n-descriptions-item label="当前节点">{{ order.current_node_id ? (nodeLabels[order.current_node_id] || '节点' + order.current_node_id) : '-' }}</n-descriptions-item>
        <n-descriptions-item label="状态"><n-tag :type="statusType">{{ statusText }}</n-tag></n-descriptions-item>
      </n-descriptions>

      <n-divider />
      <n-h4>流转历史</n-h4>
      <n-timeline v-if="history.length">
        <n-timeline-item v-for="h in history" :key="h.id"
          :title="formatHistoryTitle(h)"
          :content="h.comment || ''" :time="formatTime(h.created_at)" />
      </n-timeline>
      <n-empty v-else description="暂无流转记录" />

      <template v-if="canApprove && order?.status === 'pending' && !justApproved">
        <n-divider />
        <n-h4>审批操作</n-h4>
        <n-form-item label="审批意见"><n-input v-model:value="comment" type="textarea" placeholder="可选" /></n-form-item>
        <n-form-item v-if="!isLastNode" label="跳转到">
          <n-select v-model:value="targetNode" :options="targetOptions" placeholder="选择目标节点" />
        </n-form-item>
        <n-space>
          <n-button type="primary" :loading="submitting" @click="doApprove('approve')">通过</n-button>
          <n-button type="error" :loading="submitting" @click="doApprove('reject')">驳回</n-button>
        </n-space>
      </template>
    </n-spin>
  </n-card>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { NCard, NSpin, NDescriptions, NDescriptionsItem, NTag, NDivider, NH4, NTimeline, NTimelineItem, NEmpty, NFormItem, NInput, NSelect, NButton, NSpace, useMessage } from 'naive-ui'
import { getOrder, approveOrder, getOrderHistory, getAllowedTargets } from '../api/orders'
import { useUserStore } from '../stores/user'
import { formatDateTime } from '../utils/time'

const props = defineProps({ id: [String, Number] })
const router = useRouter()
const message = useMessage()
const store = useUserStore()
const order = ref(null); const history = ref([]); const loading = ref(true); const submitting = ref(false)
const comment = ref(''); const targetNode = ref(null); const allowedTargets = ref([])

const canApprove = computed(() => order.value?.can_user_approve ?? false)
const justApproved = ref(false)
const isLastNode = computed(() => order.value?.current_node_id === 6)

function formatTime(t) { return formatDateTime(t) }
const nodeLabels = { 1: '订单录入', 2: '技术评审', 3: '生产排期', 4: '生产执行', 5: '质检验收', 6: '尾款结清' }
function formatHistoryTitle(h) {
  const name = h.operator_name || '未知'
  const nodeName = nodeLabels[h.from_node] || ('节点' + h.from_node)
  if (h.action === 'submit') return '订单创建 (' + name + ')'
  const action = h.action === 'approve' ? '审批通过' : '驳回'
  const to = h.to_node ? ' → ' + (nodeLabels[h.to_node] || ('节点' + h.to_node)) : ''
  return nodeName + ' — ' + action + ' (' + name + ')' + to
}
const statusMap = { pending: ['warning', '待审批'], approved: ['info', '已通过'], rejected: ['error', '已驳回'], completed: ['success', '已完成'] }
const statusType = computed(() => statusMap[order.value?.status]?.[0] || 'default')
const statusText = computed(() => statusMap[order.value?.status]?.[1] || order.value?.status)

// Target options: all subsequent nodes, default to next one
const targetOptions = computed(() => {
  if (!allowedTargets.value.length) return []
  return allowedTargets.value
    .sort((a, b) => a - b)
    .map(t => ({ label: (nodeLabels[t] || '节点 ' + t), value: t }))
})

// Default to next sequential node
watch(targetOptions, (opts) => {
  if (opts.length && targetNode.value === null) {
    targetNode.value = opts[0].value
  }
}, { immediate: true })

async function load() {
  loading.value = true
  try {
    const [o, h] = await Promise.all([
      getOrder(props.id),
      getOrderHistory(props.id),
    ])
    order.value = o.data; history.value = h.data
    // Fetch allowed targets only if user can approve this order
    if (o.data.can_user_approve && o.data.status === 'pending') {
      const t = await getAllowedTargets(props.id)
      allowedTargets.value = t.data
    } else {
      allowedTargets.value = []
    }
    // Reset target node to default (next sequential)
    targetNode.value = null
  } catch (e) { message.error(e.response?.data?.detail || '加载失败') }
  finally { loading.value = false }
}

async function doApprove(action) {
  submitting.value = true
  try {
    const tid = (action === 'reject') ? null : (targetNode.value || null)
    await approveOrder(props.id, { action, target_node_id: tid, comment: comment.value })
    message.success(action === 'approve' ? '审批通过' : '已驳回')
    justApproved.value = true
    await load()
  } catch (e) { message.error(e.response?.data?.detail || '操作失败') }
  finally { submitting.value = false }
}

onMounted(load)
</script>

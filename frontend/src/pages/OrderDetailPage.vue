<template>
  <n-card :title="'订单 #' + (order?.order_no || id)">
    <n-spin :show="loading">
      <n-descriptions v-if="order" bordered :column="2">
        <n-descriptions-item label="订单编号">{{ order.order_no }}</n-descriptions-item>
        <n-descriptions-item label="客户">{{ order.customer_name }}</n-descriptions-item>
        <n-descriptions-item label="产品">{{ order.product_desc || '-' }}</n-descriptions-item>
        <n-descriptions-item label="金额">{{ (order.amount || 0).toLocaleString() }}</n-descriptions-item>
        <n-descriptions-item label="当前节点">{{ order.current_node_id }}</n-descriptions-item>
        <n-descriptions-item label="状态"><n-tag :type="statusType">{{ order.status }}</n-tag></n-descriptions-item>
      </n-descriptions>

      <n-divider />
      <n-h4>流转历史</n-h4>
      <n-timeline v-if="history.length">
        <n-timeline-item v-for="h in history" :key="h.id" :content="h.comment || ''"
          :title="`${h.action}  [${h.from_node}] → [${h.to_node}]`" :time="h.created_at?.slice(0, 16)" />
      </n-timeline>

      <template v-if="canApprove">
        <n-divider />
        <n-h4>审批操作</n-h4>
        <n-form-item label="审批意见"><n-input v-model:value="comment" type="textarea" placeholder="可选" /></n-form-item>
        <n-form-item label="跳转到"><n-select v-model:value="targetNode" :options="targetOptions" placeholder="选择跳转目标" /></n-form-item>
        <n-space><n-button type="primary" @click="doApprove('approve')">通过并跳转</n-button>
          <n-button type="error" @click="doApprove('reject')">驳回</n-button></n-space>
      </template>
    </n-spin>
  </n-card>
</template>
<script setup>
import { ref, computed, onMounted, h } from 'vue'
import { useMessage, NCard, NSpin, NDescriptions, NDescriptionsItem, NTag, NDivider, NH4, NTimeline, NTimelineItem, NFormItem, NInput, NSelect, NButton, NSpace } from 'naive-ui'
import { getOrder, approveOrder, getOrderHistory, getAllowedTargets } from '../api/orders'
import { useUserStore } from '../stores/user'
const props = defineProps({ id: [String, Number] })
const message = useMessage()
const store = useUserStore()
const order = ref(null); const history = ref([]); const loading = ref(true); const comment = ref('')
const targetNode = ref(null); const allowedTargets = ref([])
const canApprove = computed(() => store.isAdmin || store.isApprover)
const statusType = computed(() => ({ pending: 'warning', approved: 'success', completed: 'info', rejected: 'error' }[order.value?.status] || 'default'))
const targetOptions = computed(() => allowedTargets.value.map(t => ({ label: `节点 ${t}`, value: t })))
async function load() {
  loading.value = true
  try {
    const [o, h, t] = await Promise.all([getOrder(props.id), getOrderHistory(props.id), canApprove.value ? getAllowedTargets(props.id) : Promise.resolve({ data: [] })])
    order.value = o.data; history.value = h.data; allowedTargets.value = t.data
  } catch (e) { message.error(e.response?.data?.detail || '加载失败') }
  finally { loading.value = false }
}
async function doApprove(action) {
  try {
    await approveOrder(props.id, { action, target_node_id: targetNode.value, comment: comment.value })
    message.success(action === 'approve' ? '审批通过' : '已驳回')
    comment.value = ''; targetNode.value = null; await load()
  } catch (e) { message.error(e.response?.data?.detail || '操作失败') }
}
onMounted(load)
</script>

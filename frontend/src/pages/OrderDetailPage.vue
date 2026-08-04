<template>
  <n-card class="page-card" :title="'订单 #' + (order?.order_no || id)">
    <n-spin :show="loading">
      <n-descriptions v-if="order" bordered :column="2">
        <n-descriptions-item label="订单编号">{{ order.order_no }}</n-descriptions-item>
        <n-descriptions-item label="客户">{{ order.customer_name }}</n-descriptions-item>
        <n-descriptions-item label="产品">{{ order.product_desc || '-' }}</n-descriptions-item>
        <n-descriptions-item label="金额">{{ (order.amount || 0).toLocaleString() }}</n-descriptions-item>
        <n-descriptions-item label="当前节点">{{ currentNodeName }}</n-descriptions-item>
        <n-descriptions-item label="状态"><n-tag :type="statusType">{{ statusText }}</n-tag></n-descriptions-item>
      </n-descriptions>

      <template v-if="flow?.nodes?.length">
        <n-divider />
        <n-h4>审批流程</n-h4>
        <ApprovalFlow :nodes="flow.nodes" />
        <ApprovalLevels :levels="currentNodeLevels" />
      </template>

      <n-divider />
      <n-h4>流转历史</n-h4>
      <n-timeline v-if="history.length" class="history-timeline">
        <n-timeline-item v-for="item in history" :key="item.id"
          :type="historyItemType(item)" :title="formatHistoryTitle(item)" :content="item.comment || ''" :time="formatTime(item.created_at)">
          <template #icon><span :class="['history-icon', item.action]">{{ historyIcon(item) }}</span></template>
        </n-timeline-item>
      </n-timeline>
      <n-empty v-else description="暂无流转记录" />

      <template v-if="canApprove && order?.status === 'pending' && !justApproved">
        <n-divider />
        <n-h4>审批操作</n-h4>
        <n-form-item label="审批意见"><n-input v-model:value="comment" type="textarea" placeholder="可选" /></n-form-item>
        <n-space>
          <n-button type="primary" :loading="submitting" @click="prepareApprove">通过</n-button>
          <n-button type="error" :loading="submitting" @click="showRejectDialog = true">驳回</n-button>
        </n-space>
      </template>
    </n-spin>

    <n-modal v-model:show="showRouteDialog" :mask-closable="false">
      <n-card style="width:480px" :title="isFinalNode ? '确认完成订单' : '确认下一流转节点'">
        <n-space vertical>
          <n-text v-if="isFinalNode">当前为最终节点，确认后订单将完成。</n-text>
          <n-form-item v-else label="下一节点">
            <n-select v-model:value="selectedTarget" :options="targetOptions" placeholder="请选择下一节点" />
          </n-form-item>
          <n-space justify="end">
            <n-button @click="showRouteDialog = false">取消</n-button>
            <n-button type="primary" :disabled="!isFinalNode && !selectedTarget" :loading="submitting" @click="confirmRoute">
              {{ isFinalNode ? '完成订单' : '确认并流转' }}
            </n-button>
          </n-space>
        </n-space>
      </n-card>
    </n-modal>

    <n-modal v-model:show="showRejectDialog" :mask-closable="false">
      <n-card style="width:520px" title="驳回">
        <n-space vertical>
          <n-form-item label="驳回目标">
            <n-radio-group v-model:value="rejectTarget">
              <n-space vertical>
                <n-radio value="current_node_start">重新走当前节点全部级别（回到 L1）</n-radio>
                <n-radio value="prev_level" :disabled="!levelInfo || levelInfo.level_order <= 1">仅上一级别重新审批</n-radio>
                <n-radio value="prev_node" :disabled="order?.current_node_id === 1">回到上一节点重新审批</n-radio>
              </n-space>
            </n-radio-group>
          </n-form-item>
          <n-form-item label="驳回意见">
            <n-input v-model:value="rejectComment" type="textarea" placeholder="请说明驳回原因" />
          </n-form-item>
          <n-space justify="end">
            <n-button @click="showRejectDialog = false">取消</n-button>
            <n-button type="error" :loading="submitting" @click="doReject">确认驳回</n-button>
          </n-space>
        </n-space>
      </n-card>
    </n-modal>
  </n-card>
</template>

<script>
import { nodeLabels } from '../utils/constants'

export function defaultTargetId(targets) {
  return Array.isArray(targets) && targets.length ? targets[0] : null
}

export function formatHistoryTitle(item) {
  const name = item.operator_name || '未知'
  const fromName = item.from_node ? (nodeLabels[item.from_node] || '节点' + item.from_node) : '系统'
  const toName = item.to_node ? (nodeLabels[item.to_node] || '节点' + item.to_node) : ''
  if (item.action === 'submit') return '订单录入 → ' + (toName || '订单初审') + ' (' + name + ')'
  if (item.action === 'skip') return fromName + ' → ' + (toName || '后续节点') + ' · 已跳过此节点 (' + name + ')'
  if (item.action === 'reject') return fromName + ' → 驳回 (' + name + ')'
  return fromName + ' → ' + (toName || '当前节点') + ' · 审批通过 (' + name + ')'
}
</script>

<script setup>
import { ref, computed, onMounted } from 'vue'
import {
  NCard, NSpin, NDescriptions, NDescriptionsItem, NTag, NDivider, NH4, NTimeline, NTimelineItem,
  NEmpty, NFormItem, NInput, NSelect, NButton, NSpace, NModal, NRadioGroup, NRadio, NText, useMessage,
} from 'naive-ui'
import ApprovalFlow from '../components/ApprovalFlow.vue'
import ApprovalLevels from '../components/ApprovalLevels.vue'
import { getOrder, approveOrder, getOrderHistory, getOrderLevel, getApprovalFlow, getAllowedTargets } from '../api/orders'
import { nodeLabels } from '../utils/constants'
import { formatDateTime } from '../utils/time'

const props = defineProps({ id: [String, Number] })
const message = useMessage()
const order = ref(null)
const history = ref([])
const flow = ref(null)
const levelInfo = ref(null)
const targets = ref([])
const loading = ref(true)
const submitting = ref(false)
const comment = ref('')
const justApproved = ref(false)
const showRouteDialog = ref(false)
const selectedTarget = ref(null)
const showRejectDialog = ref(false)
const rejectTarget = ref('prev_node')
const rejectComment = ref('')

const canApprove = computed(() => order.value?.can_user_approve ?? false)
const isFinalNode = computed(() => order.value?.current_node_id === 6 || targets.value.length === 0)
const currentNodeLevels = computed(() => flow.value?.nodes?.find(node => node.node_id === order.value?.current_node_id)?.levels || [])
const currentNodeName = computed(() => order.value?.current_node_id ? (nodeLabels[order.value.current_node_id] || '节点' + order.value.current_node_id) : '-')
const targetOptions = computed(() => targets.value.map(id => ({ label: nodeLabels[id] || '节点' + id, value: id })))
const isLastLevel = computed(() => {
  if (!levelInfo.value || !currentNodeLevels.value.length) return false
  return levelInfo.value.level_order === Math.max(...currentNodeLevels.value.map(level => level.level_order))
})
const actionCompletesLevel = computed(() => {
  if (!levelInfo.value) return false
  return levelInfo.value.approved_count + 1 >= levelInfo.value.required_count
})
const needsRouteConfirmation = computed(() => isLastLevel.value && actionCompletesLevel.value)
const statusType = computed(() => order.value?.status === 'completed' ? 'success' : (order.value?.status === 'rejected' ? 'error' : 'warning'))
const statusText = computed(() => order.value?.status === 'completed' ? '已完成' : (order.value?.status === 'rejected' ? '已驳回' : '审批中'))

function formatTime(value) { return formatDateTime(value) }
function historyNodeName(nodeId) {
  return nodeId ? (nodeLabels[nodeId] || '节点' + nodeId) : '系统'
}

function formatHistoryTitle(item) {
  const name = item.operator_name || '未知'
  const fromName = historyNodeName(item.from_node)
  const toName = item.to_node ? historyNodeName(item.to_node) : ''
  if (item.action === 'skip') return fromName + ' → ' + (toName || '后续节点') + ' · 已跳过此节点 (' + name + ')'
  if (item.action === 'submit') return '订单录入 → ' + (toName || '订单初审') + ' (' + name + ')'
  if (item.action === 'reject') return fromName + ' → 驳回 (' + name + ')'
  return fromName + ' → ' + (toName || '当前节点') + ' · 审批通过 (' + name + ')'
}

function historyItemType(item) {
  if (item.action === 'reject') return 'error'
  if (item.action === 'approve') return 'success'
  if (item.action === 'submit') return 'info'
  return 'default'
}

function historyIcon(item) {
  if (item.action === 'reject') return '×'
  if (item.action === 'approve') return '✓'
  if (item.action === 'submit') return '↗'
  return '•'
}

async function load() {
  loading.value = true
  try {
    const [orderResponse, historyResponse, levelResponse, flowResponse] = await Promise.all([
      getOrder(props.id),
      getOrderHistory(props.id),
      getOrderLevel(props.id).catch(() => ({ data: null })),
      getApprovalFlow(props.id),
    ])
    order.value = orderResponse.data
    history.value = historyResponse.data
    levelInfo.value = levelResponse.data
    flow.value = flowResponse.data
    if (order.value.can_user_approve) {
      const targetResponse = await getAllowedTargets(props.id)
      targets.value = targetResponse.data
      selectedTarget.value = defaultTargetId(targets.value)
      rejectTarget.value = order.value.current_node_id === 1 ? 'current_node_start' : 'prev_node'
    }
  } catch (error) {
    message.error(error.response?.data?.detail || '加载失败')
  } finally { loading.value = false }
}

async function prepareApprove() {
  if (needsRouteConfirmation.value) {
    showRouteDialog.value = true
    return
  }
  await submitApprove(null)
}

async function confirmRoute() {
  await submitApprove(isFinalNode.value ? null : selectedTarget.value)
  showRouteDialog.value = false
}

async function submitApprove(targetNodeId) {
  submitting.value = true
  try {
    await approveOrder(props.id, { action: 'approve', target_node_id: targetNodeId, comment: comment.value })
    message.success('审批通过')
    justApproved.value = true
    await load()
  } catch (error) {
    message.error(error.response?.data?.detail || '操作失败')
  } finally { submitting.value = false }
}

async function doReject() {
  submitting.value = true
  try {
    await approveOrder(props.id, { action: 'reject', reject_target: rejectTarget.value, comment: rejectComment.value })
    message.success('已驳回')
    showRejectDialog.value = false
    justApproved.value = true
    await load()
  } catch (error) {
    message.error(error.response?.data?.detail || '驳回失败')
  } finally { submitting.value = false }
}

onMounted(load)
</script>

<style scoped>
.history-timeline { margin-top: 4px; }
.history-icon {
  display: inline-flex;
  width: 20px;
  height: 20px;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  background: #e8f1ff;
  color: #2563eb;
  font-size: 13px;
  font-weight: 700;
}
.history-icon.approve { background: #e9f8ef; color: #159a68; }
.history-icon.reject { background: #fff0f0; color: #dc4b4b; }
.history-icon.submit { background: #e8f1ff; color: #2563eb; }
</style>

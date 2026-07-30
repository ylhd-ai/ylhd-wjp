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

      <!-- 多级审批状态 -->
      <template v-if="levelInfo">
        <n-divider />
        <n-h4>多级审批状态</n-h4>
        <n-card size="small" :bordered="true">
          <n-space vertical>
            <n-space align="center">
              <n-tag type="info" size="small">L{{ levelInfo.level_order }}</n-tag>
              <span style="font-weight:500">{{ levelInfo.level_name }}</span>
              <n-tag size="small" :type="levelInfo.approval_mode === 'parallel' ? 'success' : 'default'">
                {{ levelInfo.approval_mode === 'parallel' ? '并行' : '顺序' }}
              </n-tag>
              <n-tag size="small" :type="levelInfo.level_status === 'in_progress' ? 'warning' : 'default'">
                {{ levelInfo.level_status }}
              </n-tag>
            </n-space>
            <n-space align="center" v-if="levelInfo.approval_mode === 'parallel'">
              <span style="color:#888">已通过:</span>
              <n-tag :type="levelInfo.approved_count >= levelInfo.required_count ? 'success' : 'warning'">
                {{ levelInfo.approved_count }} / {{ levelInfo.required_count }}
              </n-tag>
            </n-space>
            <n-progress
              v-if="levelInfo.approval_mode === 'parallel'"
              type="line"
              :percentage="Math.min(100, Math.round((levelInfo.approved_count / levelInfo.required_count) * 100))"
              :show-indicator="false"
            />
          </n-space>
        </n-card>
      </template>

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

        <!-- 审批动作切换：普通 approve / reject / reject with target -->
        <n-space>
          <n-button type="primary" :loading="submitting" @click="doApprove('approve')">通过</n-button>
          <n-button type="error" :loading="submitting" @click="showRejectDialog = true">驳回</n-button>
        </n-space>
      </template>
    </n-spin>

    <!-- 驳回目标选择弹窗 -->
    <n-modal v-model:show="showRejectDialog" title="驳回">
      <n-card style="width:520px">
        <n-space vertical>
          <n-form-item label="驳回目标">
            <n-radio-group v-model:value="rejectTarget">
              <n-space vertical>
                <n-radio value="current_node_start">重新走当前节点全部级别（回到 L1）</n-radio>
                <n-radio value="prev_level" :disabled="!levelInfo || levelInfo.level_order <= 1">仅上一级别重新审批</n-radio>
                <n-radio value="prev_node">回到上一节点重新审批</n-radio>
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

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  NCard, NSpin, NDescriptions, NDescriptionsItem, NTag, NDivider, NH4, NTimeline, NTimelineItem,
  NEmpty, NFormItem, NInput, NSelect, NButton, NSpace, NModal, NRadioGroup, NRadio, NProgress, useMessage,
} from 'naive-ui'
import { getOrder, approveOrder, getOrderHistory, getOrderLevel } from '../api/orders'
import { useUserStore } from '../stores/user'
import { formatDateTime } from '../utils/time'

const props = defineProps({ id: [String, Number] })
const router = useRouter()
const message = useMessage()
const store = useUserStore()
const order = ref(null); const history = ref([]); const loading = ref(true); const submitting = ref(false)
const levelInfo = ref(null)
const comment = ref('')

const canApprove = computed(() => order.value?.can_user_approve ?? false)
const justApproved = ref(false)
const isLastNode = computed(() => order.value?.current_node_id === 6)

// 驳回弹窗
const showRejectDialog = ref(false)
const rejectTarget = ref('current_node_start')
const rejectComment = ref('')

function formatTime(t) { return formatDateTime(t) }
const nodeLabels = { 1: '订单录入', 2: '技术评审', 3: '生产排期', 4: '生产执行', 5: '质检验收', 6: '尾款结清' }
function formatHistoryTitle(h) {
  const name = h.operator_name || '未知'
  const nodeName = h.from_node ? (nodeLabels[h.from_node] || ('节点' + h.from_node)) : '系统'
  if (h.action === 'submit') return '订单创建 (' + name + ')'
  const action = h.action === 'approve' ? '审批通过' : '驳回'
  const to = h.to_node ? ' → ' + (nodeLabels[h.to_node] || ('节点' + h.to_node)) : ''
  return nodeName + ' — ' + action + ' (' + name + ')' + to
}
const statusType = computed(() => order.value?.status === 'completed' ? 'success' : (order.value?.status === 'rejected' ? 'error' : 'warning'))
const statusText = computed(() => {
  if (order.value?.status === 'completed') return '已完成'
  if (order.value?.status === 'rejected') return '已驳回'
  return '审批中'
})

async function load() {
  loading.value = true
  try {
    const [o, h, lv] = await Promise.all([
      getOrder(props.id),
      getOrderHistory(props.id),
      getOrderLevel(props.id).catch(() => ({ data: null })),
    ])
    order.value = o.data; history.value = h.data
    levelInfo.value = lv.data
  } catch (e) { message.error(e.response?.data?.detail || '加载失败') }
  finally { loading.value = false }
}

async function doApprove(action) {
  submitting.value = true
  try {
    await approveOrder(props.id, { action, comment: comment.value })
    message.success('审批通过')
    justApproved.value = true
    await load()
  } catch (e) { message.error(e.response?.data?.detail || '操作失败') }
  finally { submitting.value = false }
}

async function doReject() {
  submitting.value = true
  try {
    await approveOrder(props.id, {
      action: 'reject',
      reject_target: rejectTarget.value,
      comment: rejectComment.value,
    })
    message.success('已驳回')
    showRejectDialog.value = false
    justApproved.value = true
    rejectComment.value = ''
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '驳回失败')
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

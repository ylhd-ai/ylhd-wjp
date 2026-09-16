<template>
  <n-card class="page-card">
    <n-spin :show="loading">
      <div class="detail-return">
        <n-button type="primary" @click="goBack">← 返回</n-button>
      </div>
      <n-descriptions v-if="order" bordered :column="2">
        <n-descriptions-item label="询案号">{{ order.inquiry_no || '暂无询案号' }}</n-descriptions-item>
        <n-descriptions-item label="客户">{{ order.customer_name }}</n-descriptions-item>
        <n-descriptions-item label="立项号">
          <n-space v-if="canEditProject" align="center">
            <n-input v-model:value="projectNo" placeholder="请输入立项号" size="small" />
            <n-button size="small" type="primary" @click="saveProjectNo">保存</n-button>
          </n-space>
          <span v-else>{{ order.project_no || '未填写' }}</span>
        </n-descriptions-item>
        <n-descriptions-item label="当前节点">{{ currentNodeName }}</n-descriptions-item>
        <n-descriptions-item label="状态"><n-tag :type="statusType">{{ statusText }}</n-tag></n-descriptions-item>
      </n-descriptions>

      <n-alert v-if="isMaterialStage" type="info" class="material-task-banner" title="当前资料待办">
        当前需要完成“{{ currentNodeName }}”的数据补充、附件上传或在线编辑；确认保存后点击“资料完成并流转”。
      </n-alert>
      <n-divider />
      <n-h4>连续流转</n-h4>
      <ContinuousFlow :current-stage-code="order?.current_stage_code" />
      <n-divider />
      <n-h4>附件</n-h4>
      <n-space vertical>
        <input v-if="canEditFiles" type="file" multiple accept=".xls,.xlsx,.pdf,.docx,.png,.jpg,.jpeg,.zip" @change="uploadFiles" />
        <n-list bordered v-if="files.length">
          <n-list-item v-for="file in files" :key="file.id">
            <n-space justify="space-between" align="center">
              <span>{{ file.original_name }}</span>
              <n-space>
                <n-button size="small" @click="downloadFile(file)">下载</n-button>
                <n-button v-if="file.is_excel && file.can_edit" size="small" type="primary" @click="editExcel(file)">在线编辑</n-button>
                <n-button v-if="file.can_delete" size="small" type="error" secondary @click="removeFile(file.id)">删除</n-button>
              </n-space>
            </n-space>
          </n-list-item>
        </n-list>
        <n-empty v-else description="暂无附件" />
        <n-text v-if="editorSaving" type="warning">正在等待在线编辑保存完成，请勿关闭页面。</n-text>
        <n-space>
          <n-button v-if="canEditFiles && !canApprove" type="primary" :loading="submitting || editorSaving" :disabled="editorIsOpen || editorSaving" @click="completeStage">资料完成并流转</n-button>
          <n-button v-if="canRejectStage" type="error" secondary :loading="submitting" :disabled="editorIsOpen || editorSaving" @click="showMaterialRejectDialog = true">驳回资料</n-button>
        </n-space>
      </n-space>

      <template v-if="flow?.nodes?.length">
        <n-divider />
        <n-h4>审批流程</n-h4>
        <ApprovalFlow :nodes="flow.nodes" :selected-node-id="selectedNodeId" @node-select="selectApprovalNode" />
        <ApprovalLevels
          v-if="selectedNodeId"
          :node-name="selectedNode?.name || ''"
          :rounds="selectedNodeDetail?.rounds || []"
          :loading="detailLoading"
        />
        <n-empty v-else description="暂无可查看的审批明细" />
      </template>

      <n-divider />
      <n-h4>流转历史</n-h4>
      <template v-if="history.length">
        <n-card class="history-overview" size="small">
          <n-space vertical size="small">
            <n-text>流转概览</n-text>
            <n-text depth="3">{{ history.length }} 次操作 · {{ rejectedHistoryCount }} 次驳回</n-text>
            <n-text depth="3">当前：{{ currentNodeName }} · {{ statusText }}</n-text>
          </n-space>
        </n-card>
        <n-timeline class="history-timeline">
          <n-timeline-item v-for="item in compactHistoryTimeline" :key="item.id"
            :type="historyItemType(item)" :title="item.title" :time="formatTime(item.created_at)">
            <template #icon><span :class="['history-icon', item.action]">{{ historyIcon(item) }}</span></template>
            <n-collapse class="history-steps">
              <n-collapse-item name="steps" :title="`⌃ 节点记录（${item.details.length} 项）`">
                <n-space vertical size="medium">
                  <template v-if="item.materialRecords.length">
                    <div class="history-record-card material-card">
                      <div class="history-card-title">资料步骤（{{ item.materialRecords.length }} 项）</div>
                      <div v-for="(detail, index) in item.materialRecords" :key="detail.id" class="history-step">
                        <div class="history-step-title">{{ index + 1 }}. {{ historyMaterialSummary(detail) }}</div>
                        <n-text depth="3">{{ formatTime(detail.created_at) }}</n-text>
                        <n-text v-if="detail.action === 'stage_reject' && detail.comment" type="error">驳回原因：{{ detail.comment }}</n-text>
                      </div>
                    </div>
                  </template>
                  <template v-if="item.approvalRecords.length">
                    <div class="history-record-card approval-card">
                      <div class="history-card-title">审批记录（{{ item.approvalRecords.length }} 项）</div>
                      <div v-for="detail in item.approvalRecords" :key="detail.id" class="history-step">
                        <div class="history-step-title">{{ approvalHistorySummary(detail) }}</div>
                        <n-text depth="3">审批人：{{ detail.operator_name || '未知' }} · {{ formatTime(detail.created_at) }}</n-text>
                        <n-text v-if="detail.comment" depth="3">意见：{{ detail.comment }}</n-text>
                      </div>
                    </div>
                  </template>
                </n-space>
              </n-collapse-item>
            </n-collapse>
          </n-timeline-item>
        </n-timeline>
      </template>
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
    <n-modal v-model:show="showMaterialRejectDialog" :mask-closable="false">
      <n-card style="width:520px" title="驳回资料">
        <n-space vertical>
          <n-text>将退回到上一资料节点，附件与已填写信息会保留。</n-text>
          <n-form-item label="驳回原因" required>
            <n-input v-model:value="materialRejectComment" type="textarea" placeholder="请填写驳回原因" />
          </n-form-item>
          <n-space justify="end">
            <n-button @click="showMaterialRejectDialog = false">取消</n-button>
            <n-button type="error" :disabled="!materialRejectComment.trim()" :loading="submitting" @click="doMaterialReject">确认驳回</n-button>
          </n-space>
        </n-space>
      </n-card>
    </n-modal>
    <n-modal v-model:show="showExcelEditor" :mask-closable="false" style="width:92vw">
      <n-card :title="editingFile?.original_name || '在线编辑Excel'" closable @close="closeExcelEditor">
        <InquiryExcelEditor v-if="showExcelEditor && editingFile" :order-id="props.id" :file-id="editingFile.id" />
      </n-card>
    </n-modal>
  </n-card>
</template>

<script>
import { nodeLabels } from '../utils/constants'

export function defaultTargetId(targets) {
  return Array.isArray(targets) && targets.length ? targets[0] : null
}

export function defaultApprovalDetailNode(nodes, role) {
  if (!Array.isArray(nodes) || !nodes.length) return null
  const isObserver = role === 'viewer' || role === 'admin'
  const viewable = isObserver ? nodes : nodes.filter(node => node.can_view_detail)
  if (!viewable.length) return null
  const current = viewable.find(node => node.status === 'current')
  if (current) return current.node_id
  const handled = [...viewable].reverse().find(node => ['completed', 'skipped', 'rejected'].includes(node.status))
  return (handled || viewable[0]).node_id
}

export function historyStageName(stageCode, nodeId) {
  const stages = {
    inquiry_start: '询案发起', bom_supplement: '报价BOM补充', finance_reference_price: '财务已给出参考价', final_price_confirm: '客户已确认价格',
    drawing_email_upload: '出图邮件上传', drawing_confirm: '确认出图', contract_upload: '合同上传', customer_order: '客户下单',
    project_form_submit: '立项单提交', project_form_supplement: '补充立项单', rd_material_confirm: '研发资料确认',
    erp_order: '下ERP订单', order_review: '订单评审', purchase_request: '采购订单申请',
    shipment_request: '出货申请', shipment_finance_review: '出货财务复核',
  }
  return stages[stageCode] || nodeLabels[nodeId] || '下一节点'
}

export function formatHistoryTitle(item) {
  if (item.action === 'stage_complete') {
    return `${historyStageName(item.from_stage_code, item.from_node)} → ${historyStageName(item.to_stage_code, item.to_node)} · 资料已完成 (${item.operator_name || '未知'})`
  }
  const name = item.operator_name || '未知'
  const fromName = item.from_node ? (nodeLabels[item.from_node] || '节点' + item.from_node) : '系统'
  const toName = item.to_node ? (nodeLabels[item.to_node] || '节点' + item.to_node) : ''
  if (item.action === 'submit') return '订单录入 → ' + (toName || '客户下单') + ' (' + name + ')'
  if (item.action === 'skip') return fromName + ' → ' + (toName || '后续节点') + ' · 已跳过此节点 (' + name + ')'
  if (item.action === 'reject') return fromName + ' → ' + (toName || '驳回') + ' · 审批驳回 (' + name + ')'
  return fromName + ' → ' + (toName || '当前节点') + ' · 审批通过 (' + name + ')'
}

export function formatHistoryStep(item) {
  const name = item.operator_name || '未知'
  const fromName = item.from_node ? (nodeLabels[item.from_node] || '节点' + item.from_node) : '系统'
  const toName = item.to_node ? (nodeLabels[item.to_node] || '节点' + item.to_node) : ''
  const fromStage = historyStageName(item.from_stage_code)
  const toStage = historyStageName(item.to_stage_code)
  if (item.action === 'submit') return '订单创建并提交至 ' + (toName || '客户下单')
  if (item.action === 'stage_complete') return fromStage + ' → ' + toStage + ' · 资料完成 (' + name + ')'
  if (item.action === 'stage_reject') return fromStage + ' → ' + toStage + ' · 资料驳回 (' + name + ')'
  if (item.action === 'project_update') return '更新立项号 (' + name + ')'
  if (item.action === 'skip') return fromName + ' 已跳过'
  if (item.action === 'reject') return fromName + ' 驳回至 ' + (toName || '当前节点') + '（' + name + '）'
  if (item.from_node && item.from_node === item.to_node) return fromName + ' 节点内审批通过（' + name + '）'
  return fromName + ' 流转至 ' + (toName || '当前节点') + '（' + name + '）'
}

export function historyMaterialSummary(item) {
  const stageName = historyStageName(item.from_stage_code, item.from_node)
  const status = item.action === 'stage_reject' ? '已驳回' : (item.action === 'stage_complete' ? '已完成' : '已更新')
  return `${stageName} · ${status}（${item.operator_name || '未知'}）`
}

export function approvalHistorySummary(item) {
  const nodeName = nodeLabels[item.from_node] || `节点${item.from_node}`
  return `${nodeName} · ${item.action === 'reject' ? '已驳回' : '已通过'}`
}

export function buildHistoryTimeline(history) {
  const pendingByNode = new Map()
  const timeline = []
  for (const item of history || []) {
    if (item.action === 'approve' && item.from_node && item.from_node === item.to_node) {
      pendingByNode.set(item.from_node, [...(pendingByNode.get(item.from_node) || []), item])
      continue
    }
    const pending = item.from_node ? (pendingByNode.get(item.from_node) || []) : []
    if (item.from_node) pendingByNode.delete(item.from_node)
    timeline.push({ ...item, details: [...pending, item] })
  }
  for (const [nodeId, details] of pendingByNode) {
    timeline.push({
      id: `pending-${nodeId}`,
      action: 'approve',
      from_node: nodeId,
      to_node: nodeId,
      operator_name: details[details.length - 1]?.operator_name,
      created_at: details[details.length - 1]?.created_at,
      details,
    })
  }
  return timeline
}

export function buildCompactHistoryTimeline(history, currentNodeId = null) {
  const groups = new Map()
  const ensureGroup = (nodeId) => {
    if (!groups.has(nodeId)) {
      groups.set(nodeId, {
        id: `node-${nodeId}`,
        nodeId,
        title: nodeLabels[nodeId] || `节点${nodeId}`,
        action: 'default',
        created_at: null,
        details: [],
        materialRecords: [],
        approvalRecords: [],
      })
    }
    return groups.get(nodeId)
  }
  const result = []
  const entry = (history || []).find(item => item.action === 'submit')
  const inquiryEntry = {
    id: 'inquiry-entry', nodeId: 0, title: '询案录入', action: 'submit', created_at: entry?.created_at || null,
    details: [], materialRecords: [], approvalRecords: [],
  }
  if (entry) result.push(inquiryEntry)
  for (const item of history || []) {
    if (item.action === 'submit') continue
    const isEntryMaterial = ['bom_supplement', 'finance_reference_price', 'final_price_confirm', 'drawing_email_upload', 'drawing_confirm', 'contract_upload']
      .includes(item.from_stage_code)
    if (isEntryMaterial) {
      if (!result.length) result.push(inquiryEntry)
      inquiryEntry.details.push(item)
      inquiryEntry.materialRecords.push(item)
      inquiryEntry.created_at = item.created_at || inquiryEntry.created_at
      continue
    }
    const nodeId = item.from_node || item.to_node
    if (!nodeId) continue
    const isMaterialRecord = ['stage_complete', 'stage_reject', 'project_update'].includes(item.action)
    const groupNodeId = isMaterialRecord ? nodeId - 1 : nodeId
    if (!groupNodeId) continue
    const group = ensureGroup(groupNodeId)
    group.details.push(item)
    group.created_at = item.created_at || group.created_at
    group.action = item.action
    if (isMaterialRecord) group.materialRecords.push(item)
    else group.approvalRecords.push(item)
  }
  if (currentNodeId && currentNodeId > 0) ensureGroup(currentNodeId)
  return [...result, ...[...groups.values()].sort((a, b) => a.nodeId - b.nodeId)]
}
</script>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NCard, NSpin, NDescriptions, NDescriptionsItem, NTag, NDivider, NH4, NTimeline, NTimelineItem, NCollapse, NCollapseItem,
  NEmpty, NFormItem, NInput, NSelect, NButton, NSpace, NModal, NRadioGroup, NRadio, NText, NList, NListItem, useMessage,
} from 'naive-ui'
import ApprovalFlow from '../components/ApprovalFlow.vue'
import ApprovalLevels from '../components/ApprovalLevels.vue'
import InquiryExcelEditor from '../components/InquiryExcelEditor.vue'
import ContinuousFlow, { flowCompletionMessage } from '../components/ContinuousFlow.vue'
import { getOrder, approveOrder, getOrderHistory, getOrderLevel, getApprovalFlow, getApprovalNodeDetail, getAllowedTargets, listInquiryFiles, uploadInquiryFiles, deleteInquiryFile, downloadInquiryFile, completeInquiryStage, rejectInquiryStage, updateProjectNo, getInquiryEditorSessions } from '../api/orders'
import { nodeLabels } from '../utils/constants'
import { formatDateTime } from '../utils/time'
import { useUserStore } from '../stores/user'
import { resolveOrderDetailReturnTo } from '../utils/order-navigation'

const props = defineProps({ id: [String, Number] })
const route = useRoute()
const router = useRouter()
const message = useMessage()
const userStore = useUserStore()
const order = ref(null)
const history = ref([])
const flow = ref(null)
const selectedNodeId = ref(null)
const selectedNodeDetail = ref(null)
const currentNodeDetail = ref(null)
const detailLoading = ref(false)
const levelInfo = ref(null)
const targets = ref([])
const loading = ref(true)
const submitting = ref(false)
const comment = ref('')
const justApproved = ref(false)
const showRouteDialog = ref(false)
const selectedTarget = ref(null)
const showRejectDialog = ref(false)
const showMaterialRejectDialog = ref(false)
const rejectTarget = ref('prev_node')
const rejectComment = ref('')
const materialRejectComment = ref('')
const files = ref([])
const projectNo = ref('')
const showExcelEditor = ref(false)
const editingFile = ref(null)
const editorSaving = ref(false)
const stageLabels = {
  inquiry_start: '询案发起', bom_supplement: '报价BOM补充', finance_reference_price: '财务已给出参考价', final_price_confirm: '客户已确认价格',
  drawing_email_upload: '出图邮件上传', drawing_confirm: '确认出图', contract_upload: '合同上传', customer_order: '客户下单',
  project_form_submit: '立项单提交', project_form_supplement: '补充立项单', rd_material_confirm: '研发资料确认',
  erp_order: '下ERP订单', order_review: '订单评审', purchase_request: '采购订单申请',
  shipment_request: '出货申请', shipment_finance_review: '出货财务复核',
}

const canApprove = computed(() => order.value?.can_user_approve ?? false)
const isFinalNode = computed(() => order.value?.current_node_id === 6 || targets.value.length === 0)
const selectedNode = computed(() => flow.value?.nodes?.find(node => node.node_id === selectedNodeId.value) || null)
const currentNodeLevels = computed(() => currentNodeDetail.value?.levels || [])
const currentNodeName = computed(() => stageLabels[order.value?.current_stage_code] || (order.value?.current_node_id ? (nodeLabels[order.value.current_node_id] || '节点' + order.value.current_node_id) : '-'))
const canEditFiles = computed(() => order.value?.can_edit_files ?? false)
const canRejectStage = computed(() => order.value?.can_reject_stage ?? false)
const canEditProject = computed(() => order.value?.current_stage_code === 'project_form_supplement' && canEditFiles.value)
const editorIsOpen = computed(() => showExcelEditor.value)
const isMaterialStage = computed(() => Boolean(order.value?.current_stage_code) && !['customer_order', 'erp_order', 'order_review', 'purchase_request', 'shipment_request', 'shipment_finance_review'].includes(order.value.current_stage_code))
const historyTimeline = computed(() => buildHistoryTimeline(history.value))
const compactHistoryTimeline = computed(() => buildCompactHistoryTimeline(history.value, order.value?.current_node_id))
const rejectedHistoryCount = computed(() => history.value.filter(item => ['reject', 'stage_reject'].includes(item.action)).length)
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

function goBack() {
  router.push(resolveOrderDetailReturnTo(route.query.return_to))
}

function historyItemType(item) {
  if (item.action === 'reject' || item.action === 'stage_reject') return 'error'
  if (item.action === 'approve') return 'success'
  if (item.action === 'submit') return 'info'
  return 'default'
}

function historyIcon(item) {
  if (item.action === 'reject' || item.action === 'stage_reject') return '×'
  if (item.action === 'approve') return '✓'
  if (item.action === 'submit') return '↗'
  return '•'
}

async function loadApprovalNodeDetail(nodeId) {
  if (!nodeId) {
    selectedNodeDetail.value = null
    return
  }
  detailLoading.value = true
  try {
    const response = await getApprovalNodeDetail(props.id, nodeId)
    selectedNodeDetail.value = response.data
    if (nodeId === order.value?.current_node_id) currentNodeDetail.value = response.data
  } catch (error) {
    selectedNodeDetail.value = null
    message.error(error.response?.data?.detail || '审批明细加载失败')
  } finally {
    detailLoading.value = false
  }
}

async function selectApprovalNode(node) {
  if (!node?.can_view_detail) return
  selectedNodeId.value = node.node_id
  await loadApprovalNodeDetail(node.node_id)
}

async function load() {
  loading.value = true
  try {
    const [orderResponse, historyResponse, levelResponse, flowResponse, filesResponse] = await Promise.all([
      getOrder(props.id),
      getOrderHistory(props.id),
      getOrderLevel(props.id).catch(() => ({ data: null })),
      getApprovalFlow(props.id),
      listInquiryFiles(props.id).catch(() => ({ data: [] })),
    ])
    order.value = orderResponse.data
    history.value = historyResponse.data
    levelInfo.value = levelResponse.data
    flow.value = flowResponse.data
    files.value = filesResponse.data
    projectNo.value = order.value.project_no || ''
    selectedNodeDetail.value = null
    currentNodeDetail.value = null
    selectedNodeId.value = defaultApprovalDetailNode(flow.value?.nodes, userStore.role)
    await loadApprovalNodeDetail(selectedNodeId.value)
    if (order.value.can_user_approve) {
      const targetResponse = await getAllowedTargets(props.id)
      targets.value = targetResponse.data
      selectedTarget.value = defaultTargetId(targets.value)
      rejectTarget.value = order.value.current_node_id === 1 ? 'current_node_start' : 'prev_node'
    }
  } catch (error) {
    if (error.response?.status === 404 && (
      route.query.after_transition === '1'
      || resolveOrderDetailReturnTo(route.query.return_to).startsWith('/transition-history')
    )) {
      message.success('资料已流转成功，您暂无后续详情查看权限，可在流转历史查看本人操作记录。')
      router.replace('/transition-history')
      return
    }
    message.error(error.response?.data?.detail || '加载失败')
  } finally { loading.value = false }
}

async function downloadFile(file) {
  try {
    const response = await downloadInquiryFile(props.id, file.id)
    const url = URL.createObjectURL(response.data)
    const link = document.createElement('a')
    link.href = url
    link.download = file.original_name
    link.click()
    URL.revokeObjectURL(url)
  } catch (error) { message.error(error.response?.data?.detail || '附件下载失败') }
}

function editExcel(file) {
  editingFile.value = file
  showExcelEditor.value = true
}

async function waitForEditorSave() {
  editorSaving.value = true
  const deadline = Date.now() + 30000
  try {
    while (Date.now() < deadline) {
      const response = await getInquiryEditorSessions(props.id)
      const pending = response.data.some(session => session.is_open || session.has_unsaved_changes || session.last_error)
      if (!pending) {
        await load()
        return true
      }
      await new Promise(resolve => setTimeout(resolve, 1000))
    }
    message.warning('文件仍在保存中，请稍后再流转。')
    return false
  } catch (error) {
    message.error(error.response?.data?.detail || '无法确认在线编辑保存状态')
    return false
  } finally {
    editorSaving.value = false
  }
}

async function closeExcelEditor() {
  showExcelEditor.value = false
  editingFile.value = null
  await waitForEditorSave()
}

async function uploadFiles(event) {
  const selected = [...(event.target.files || [])]
  if (!selected.length) return
  const data = new FormData()
  selected.forEach(file => data.append('files', file))
  try {
    await uploadInquiryFiles(props.id, data)
    message.success('附件已上传')
    await load()
  } catch (error) { message.error(error.response?.data?.detail || '附件上传失败') }
}

async function removeFile(fileId) {
  try {
    await deleteInquiryFile(props.id, fileId)
    message.success('附件已删除')
    await load()
  } catch (error) { message.error(error.response?.data?.detail || '附件删除失败') }
}

async function saveProjectNo() {
  try {
    await updateProjectNo(props.id, projectNo.value)
    message.success('立项号已保存')
    await load()
  } catch (error) { message.error(error.response?.data?.detail || '立项号保存失败') }
}

async function completeStage() {
  if (editorIsOpen.value || editorSaving.value) {
    message.warning('请先关闭在线编辑器，并等待文件保存完成。')
    return
  }
  const fromName = currentNodeName.value
  try {
    const response = await completeInquiryStage(props.id)
    message.success(flowCompletionMessage(fromName, stageLabels[response.data.current_stage_code] || '下一节点'))
    message.success('资料已流转')
    await loadAfterTransition()
  } catch (error) { message.error(error.response?.data?.detail || '资料流转失败') }
}

async function doMaterialReject() {
  if (!materialRejectComment.value.trim()) return
  if (editorIsOpen.value || editorSaving.value) {
    message.warning('请先关闭在线编辑器，并等待文件保存完成。')
    return
  }
  submitting.value = true
  try {
    await rejectInquiryStage(props.id, materialRejectComment.value.trim())
    message.success('资料已驳回至上一节点')
    materialRejectComment.value = ''
    showMaterialRejectDialog.value = false
    await loadAfterTransition()
  } catch (error) {
    message.error(error.response?.data?.detail || '资料驳回失败')
  } finally { submitting.value = false }
}

async function loadAfterTransition() {
  const previousAfterTransition = route.query.after_transition
  if (previousAfterTransition !== '1') {
    await router.replace({ query: { ...route.query, after_transition: '1' } })
  }
  await load()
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
.history-overview { margin-bottom: 12px; }
.detail-return { margin-bottom: 16px; }
.material-task-banner { margin-top: 16px; }
.history-timeline { margin-top: 4px; }
.history-steps { margin-top: 8px; }
.history-record-card { border-radius: 8px; padding: 12px 14px; }
.material-card { background: #eff6ff; border: 1px solid #bfdbfe; }
.approval-card { background: #f0fdf4; border: 1px solid #bbf7d0; }
.history-card-title { font-weight: 600; margin-bottom: 6px; }
.material-card .history-card-title { color: #1d4ed8; }
.approval-card .history-card-title { color: #15803d; }
.history-step { padding: 8px 0; border-bottom: 1px solid rgba(100, 116, 139, .18); }
.history-step:last-child { border-bottom: 0; }
.history-step-title { margin-bottom: 2px; }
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

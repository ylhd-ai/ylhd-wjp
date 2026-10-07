<template>
  <n-modal
    :show="show"
    class="history-modal-overlay"
    :mask-closable="false"
    @update:show="handleVisibility"
  >
    <n-card class="history-modal-shell history-modal-surface" :style="surfaceStyle" :bordered="true">
      <template #header>
        <div class="modal-heading" @mousedown.prevent="startDrag">
          <div>
            <span class="section-kicker">流程审计与追踪</span>
            <strong>流转历史</strong>
            <small>所有订单的节点完成、流转、驳回、跳过和系统同步记录</small>
          </div>
          <n-button class="modal-close" text @click="handleVisibility(false)">×</n-button>
        </div>
      </template>

      <n-alert v-if="errorMessage" type="error" :show-icon="true" class="history-alert">
        {{ errorMessage }}
        <template #action><n-button text type="error" @click="fetchHistory">重试</n-button></template>
      </n-alert>

      <div class="history-filters">
        <n-input v-model:value="search" clearable placeholder="搜索询案号、立项号或客户" @keyup.enter="applyFilters" />
        <n-select v-model:value="action" clearable :options="actionOptions" placeholder="全部操作类型" />
        <n-select v-model:value="phase" clearable :options="phaseOptions" placeholder="全部阶段" />
        <n-select v-model:value="operatorId" clearable :options="operatorOptions" placeholder="全部操作人" />
        <n-button type="primary" @click="applyFilters">查询</n-button>
      </div>

      <div class="history-toolbar">
        <strong>全部流程操作</strong>
        <span>共 {{ total }} 条记录　·　每页最多 50 条</span>
      </div>

      <OrderTable
        class="history-table"
        :columns="columns"
        :data="items"
        :pagination="pagination"
        :loading="loading"
        :remote="true"
        @page-change="changePage"
        @page-size-change="changePageSize"
      />
      <div ref="resizeHandle" class="resize-handle" aria-label="调整窗口大小" @mousedown.prevent.stop="startResize" />
    </n-card>
  </n-modal>
</template>

<script setup>
import { computed, h, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NAlert, NButton, NCard, NInput, NModal, NSelect } from 'naive-ui'
import OrderTable from './OrderTable.vue'
import { getTransitionHistory, getOrderFilterOptions } from '../api/orders'
import { formatDateTime } from '../utils/time'
import { orderDetailLocation } from '../utils/order-navigation'
import { phaseLabels } from '../utils/constants'
import { useRouter } from 'vue-router'

const props = defineProps({ show: { type: Boolean, default: false } })
const emit = defineEmits(['update:show'])
const router = useRouter()

const MIN_WIDTH = 820
const MIN_HEIGHT = 520
const DEFAULT_WIDTH = 1140
const DEFAULT_HEIGHT = 760
const items = ref([])
const loading = ref(false)
const errorMessage = ref('')
const search = ref('')
const action = ref(null)
const phase = ref(null)
const operatorId = ref(null)
const page = ref(1)
const pageSize = ref(50)
const total = ref(0)
const operatorOptions = ref([])
const windowWidth = ref(DEFAULT_WIDTH)
const windowHeight = ref(DEFAULT_HEIGHT)
const offsetX = ref(0)
const offsetY = ref(0)
const resizeHandle = ref(null)
const dragState = ref(null)
const resizeState = ref(null)
const pagination = ref({ page: 1, pageSize: 50, itemCount: 0, showSizePicker: true, pageSizes: [20, 50] })

const surfaceStyle = computed(() => ({
  width: `${windowWidth.value}px`,
  height: `${windowHeight.value}px`,
  maxWidth: 'calc(100vw - 32px)',
  maxHeight: 'calc(100vh - 32px)',
  transform: `translate3d(${offsetX.value}px, ${offsetY.value}px, 0)`,
  '--history-font-size': `${Math.max(11, Math.min(14, windowWidth.value / 92))}px`,
  '--history-table-height': `${Math.max(180, windowHeight.value - 300)}px`,
}))

const actionOptions = [
  { label: '节点完成', value: 'stage_complete' },
  { label: '节点驳回', value: 'stage_reject' },
  { label: '跳过节点', value: 'skip' },
  { label: '新订单录入', value: 'submit' },
  { label: 'ERP 同步', value: 'erp_sync_transition' },
  { label: 'MES 同步', value: 'mes_sync_transition' },
]
const phaseOptions = [1, 2, 3, 4, 5, 6].map(value => ({ label: phaseLabels[value] || `阶段 ${value}`, value }))

const columns = [
  { title: '询案号', key: 'inquiry_no', width: 145, ellipsis: { tooltip: true }, render: row => h('span', { class: 'history-id-cell' }, row.inquiry_no || '-') },
  { title: '立项号', key: 'project_no', width: 165, ellipsis: { tooltip: true }, render: row => h('span', { class: 'history-id-cell' }, row.project_no || '-') },
  { title: '客户', key: 'customer_name', width: 105, ellipsis: { tooltip: true } },
  { title: '流程阶段', key: 'phase_name', width: 120, ellipsis: { tooltip: true }, render: row => row.phase_name || row.stage_name || '-' },
  { title: '节点流转', key: 'flow', width: 215, render: row => h('div', { class: 'history-flow' }, [row.from_stage_label || row.from_node_label || '-', h('span', '→'), h('strong', row.to_stage_label || row.to_node_label || row.from_stage_label || row.from_node_label || '-')]) },
  { title: '操作结果', key: 'action_label', width: 105, render: row => h('span', { class: ['history-action', actionTone(row.action)] }, row.action_label) },
  { title: '操作人', key: 'operator_name', width: 100, render: row => row.operator_name || '-' },
  { title: '操作时间 / 意见', key: 'created_at', width: 180, render: row => h('div', { class: 'history-time' }, [h('span', { class: 'history-time-value' }, formatDateTime(row.created_at)), h('span', { class: 'history-time-comment', title: row.comment || '无操作意见' }, row.comment || '无操作意见')]) },
  { title: '操作', key: 'actions', width: 82, fixed: 'right', render: row => h(NButton, { class: 'history-action-button', size: 'small', type: 'primary', onClick: () => openOrder(row.order_id) }, { default: () => '查看' }) },
]

function actionTone(value) {
  if (value === 'stage_reject') return 'reject'
  if (value === 'skip') return 'skip'
  if (value === 'stage_complete') return 'complete'
  return 'flow'
}

function handleVisibility(value) {
  emit('update:show', value)
}

function applyFilters() {
  page.value = 1
  fetchHistory()
}

function changePage(value) {
  page.value = value
  fetchHistory()
}

function changePageSize(value) {
  pageSize.value = Math.min(Number(value) || 50, 50)
  page.value = 1
  fetchHistory()
}

function openOrder(orderId) {
  if (!orderId) return
  emit('update:show', false)
  router.push(orderDetailLocation(orderId, '/orders'))
}

function viewportBounds() {
  return { width: window.innerWidth, height: window.innerHeight }
}

function clampOffset(nextX, nextY, width = windowWidth.value, height = windowHeight.value) {
  const viewport = viewportBounds()
  const centeredLeft = (viewport.width - width) / 2
  const centeredTop = (viewport.height - height) / 2
  const minX = 16 - centeredLeft
  const maxX = viewport.width - width - 16 - centeredLeft
  const minY = 16 - centeredTop
  const maxY = viewport.height - height - 16 - centeredTop
  offsetX.value = Math.min(Math.max(nextX, minX), Math.max(minX, maxX))
  offsetY.value = Math.min(Math.max(nextY, minY), Math.max(minY, maxY))
}

function resetWindowPosition() {
  const viewport = viewportBounds()
  windowWidth.value = Math.min(DEFAULT_WIDTH, viewport.width - 32)
  windowHeight.value = Math.min(DEFAULT_HEIGHT, viewport.height - 32)
  offsetX.value = 0
  offsetY.value = 0
}

function startDrag(event) {
  if (event.button !== 0) return
  dragState.value = { x: event.clientX, y: event.clientY, offsetX: offsetX.value, offsetY: offsetY.value }
  window.addEventListener('mousemove', onDrag)
  window.addEventListener('mouseup', stopDrag)
}

function onDrag(event) {
  if (!dragState.value) return
  clampOffset(dragState.value.offsetX + event.clientX - dragState.value.x, dragState.value.offsetY + event.clientY - dragState.value.y)
}

function stopDrag() {
  dragState.value = null
  window.removeEventListener('mousemove', onDrag)
  window.removeEventListener('mouseup', stopDrag)
}

function startResize(event) {
  if (event.button !== 0) return
  resizeState.value = { x: event.clientX, y: event.clientY, width: windowWidth.value, height: windowHeight.value, offsetX: offsetX.value, offsetY: offsetY.value }
  window.addEventListener('mousemove', onResize)
  window.addEventListener('mouseup', stopResize)
}

function onResize(event) {
  if (!resizeState.value) return
  const viewport = viewportBounds()
  const nextWidth = Math.min(Math.max(MIN_WIDTH, resizeState.value.width + event.clientX - resizeState.value.x), viewport.width - 32)
  const nextHeight = Math.min(Math.max(MIN_HEIGHT, resizeState.value.height + event.clientY - resizeState.value.y), viewport.height - 32)
  windowWidth.value = nextWidth
  windowHeight.value = nextHeight
  clampOffset(resizeState.value.offsetX + (nextWidth - resizeState.value.width) / 2, resizeState.value.offsetY + (nextHeight - resizeState.value.height) / 2, nextWidth, nextHeight)
}

function stopResize() {
  resizeState.value = null
  window.removeEventListener('mousemove', onResize)
  window.removeEventListener('mouseup', stopResize)
}

function handleViewportResize() {
  const viewport = viewportBounds()
  windowWidth.value = Math.min(windowWidth.value, viewport.width - 32)
  windowHeight.value = Math.min(windowHeight.value, viewport.height - 32)
  clampOffset(offsetX.value, offsetY.value)
}

async function loadOperatorOptions() {
  try {
    const response = await getOrderFilterOptions()
    operatorOptions.value = (response.data?.handlers || []).map(item => ({ label: item.name, value: item.id }))
  } catch {
    operatorOptions.value = []
  }
}

async function fetchHistory() {
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await getTransitionHistory({ page: page.value, page_size: pageSize.value, search: search.value || undefined, action: action.value || undefined, phase: phase.value || undefined, operator_id: operatorId.value || undefined })
    items.value = response.data?.items || []
    total.value = response.data?.total || 0
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: total.value }
  } catch (error) {
    errorMessage.value = error.response?.data?.detail || '流转历史加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

watch(() => props.show, (visible) => {
  if (visible) {
    resetWindowPosition()
    loadOperatorOptions()
    fetchHistory()
  }
})

onMounted(() => window.addEventListener('resize', handleViewportResize))
onBeforeUnmount(() => {
  stopDrag()
  stopResize()
  window.removeEventListener('resize', handleViewportResize)
})
</script>

<style scoped>
.history-modal-overlay :deep(.n-modal-container) { align-items: center; justify-content: center; }
.history-modal-surface { min-width: 820px; min-height: 520px; position: relative; overflow: hidden; border-radius: 12px; font-size: var(--history-font-size); transition: width .12s ease, height .12s ease; }
.modal-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; cursor: move; user-select: none; }
.modal-heading strong { display: block; margin-top: 3px; color: #163254; font-size: clamp(18px, calc(var(--history-font-size) * 1.6), 24px); }
.modal-heading small { display: block; margin-top: 4px; color: #71839c; font-size: clamp(11px, var(--history-font-size), 14px); font-weight: 400; }
.section-kicker { color: #6e88a8; font-size: clamp(10px, calc(var(--history-font-size) * .85), 12px); letter-spacing: .08em; }
.modal-close { cursor: pointer; font-size: 22px; line-height: 1; }
.history-alert { margin-bottom: 12px; }
.history-filters { display: grid; grid-template-columns: minmax(220px, 1.35fr) repeat(3, minmax(130px, 1fr)) auto; gap: 8px; padding: 13px 0; border-bottom: 1px solid #e5ecf4; }
.history-toolbar { display: flex; align-items: center; justify-content: space-between; padding: 13px 0 9px; color: #8293a8; font-size: clamp(11px, var(--history-font-size), 14px); }
.history-toolbar strong { color: #163254; font-size: clamp(13px, calc(var(--history-font-size) * 1.1), 16px); }
.history-table :deep(.n-data-table-wrapper) { max-height: var(--history-table-height); overflow: auto; }
.history-table :deep(.n-data-table-table) { min-width: 1200px; table-layout: fixed; }
.history-table :deep(.n-data-table-th) { height: 36px; background: #f7f9fc; color: #637993; font-size: clamp(10px, calc(var(--history-font-size) * .85), 12px); white-space: nowrap; }
.history-table :deep(.n-data-table-td) { height: 54px; padding: 7px 10px; color: #2d4868; font-size: var(--history-font-size); }
.history-table :deep(.n-data-table-pagination) { margin-top: 14px; }
.history-id-cell { display: block; overflow: hidden; color: #1e477f; font-weight: 600; text-overflow: ellipsis; white-space: nowrap; }
.history-flow { display: flex; align-items: center; gap: 5px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.history-flow span { color: #9aadc2; }
.history-action { display: inline-flex; padding: 3px 8px; border-radius: 999px; font-size: clamp(10px, calc(var(--history-font-size) * .85), 12px); white-space: nowrap; }
.history-action.flow { color: #2563eb; background: #edf4ff; }.history-action.complete { color: #12815b; background: #eaf8f1; }.history-action.skip { color: #b76706; background: #fff5e5; }.history-action.reject { color: #c34353; background: #fff0f1; }
:deep(.history-time) { display: grid; min-width: 0; gap: 3px; }.history-time-value { display: block; overflow: hidden; color: #2d4868; line-height: 1.25; white-space: nowrap; text-overflow: ellipsis; }.history-time-comment { display: block; overflow: hidden; color: #8b9bb0; font-size: clamp(10px, calc(var(--history-font-size) * .8), 12px); line-height: 1.35; white-space: normal; text-overflow: ellipsis; }
.history-action-button { min-width: 58px; color: #fff !important; background: #138a63 !important; border-radius: 5px; font-weight: 600; }
.history-action-button:hover { background: #0d6f50 !important; }
.resize-handle { position: absolute; right: 3px; bottom: 3px; width: 18px; height: 18px; cursor: nwse-resize; background: linear-gradient(135deg, transparent 0 45%, #8fa4bb 46% 52%, transparent 53% 64%, #8fa4bb 65% 71%, transparent 72%); }
@media (max-width: 900px) { .history-filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }.history-filters :deep(.n-button) { width: 100%; }.history-table :deep(.n-data-table-table) { min-width: 1160px; } }
</style>
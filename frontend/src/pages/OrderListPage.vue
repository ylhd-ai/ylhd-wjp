<template>
  <main class="order-list-page">
    <header class="page-heading">
      <div>
        <h1>订单列表</h1>
        <p>当前阶段、节点、客户信息和处理人一屏可见。</p>
      </div>
    </header>

    <div v-if="activeFilter" class="active-filter">
      <span>当前汇总筛选：</span>
      <n-tag type="info" closable @close="clearFilter">{{ activeFilter.label }}</n-tag>
    </div>

    <section class="filter-bar" aria-label="订单筛选">
      <n-select
        v-model:value="nodeFilter"
        :options="nodeOpts"
        placeholder="全部阶段"
        clearable
        @update:value="(value) => updateListContext({ nodeFilter: value, page: 1 })"
      />
      <n-select
        v-model:value="stageFilter"
        :options="stageOpts"
        placeholder="全部节点"
        clearable
        @update:value="(value) => updateListContext({ stageFilter: value, page: 1 })"
      />
      <n-select
        v-model:value="handlerFilter"
        :options="handlerOpts"
        placeholder="全部处理人"
        clearable
        @update:value="(value) => updateListContext({ handlerFilter: value, page: 1 })"
      />
      <n-select
        v-model:value="filterType"
        :options="lifecycleOpts"
        placeholder="生命周期：全部"
        clearable
        @update:value="(value) => updateListContext({ filterType: value, page: 1 })"
      /><n-select
        v-model:value="statusFilter"
        :options="statusOpts"
        placeholder="订单状态：全部"
        clearable
        @update:value="(value) => updateListContext({ statusFilter: value, page: 1 })"
      />
      <n-input
        v-model:value="search"
        class="search-filter"
        placeholder="搜索询案号、立项号或客户"
        clearable
        @update:value="(value) => updateListContext({ search: value, page: 1 })"
      />
    </section>

    <n-card class="order-list-card" :bordered="false">
      <OrderTable
        :columns="columns"
        :data="orders"
        :pagination="pagination"
        :loading="loading"
        :row-class-name="orderRowClassName"
        @page-change="(p) => updateListContext({ page: p })"
        @page-size-change="(s) => updateListContext({ pageSize: s, page: 1 })"
      />
    </n-card>
  </main>
</template>

<script setup>
import { computed, h, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NCard, NInput, NSelect, NTag, useMessage } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { getOrderFilterOptions, listOrders } from '../api/orders'
import { formatDateTime } from '../utils/time'
import { filterTypeMap, nodeLabels, phaseLabels, stageLabels } from '../utils/constants'
import { orderDetailLocation, orderListReturnPath } from '../utils/order-navigation'

const router = useRouter()
const route = useRoute()
const message = useMessage()
const orders = ref([])
const loading = ref(false)
const search = ref('')
const nodeFilter = ref(null)
const stageFilter = ref(null)
const handlerFilter = ref(null)
const handlerOpts = ref([])
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const filterType = ref(null)
const statusFilter = ref(null)
const stageNodeFilter = ref(null)
const stageScope = ref(null)
const pagination = ref({ page: 1, pageSize: 20, itemCount: 0, showSizePicker: true, pageSizes: [10, 20, 50] })
const nodeOpts = [1, 2, 3, 4, 5, 6].map((id) => ({ label: phaseLabels[id] || nodeLabels[id], value: id }))
const stageOpts = Object.entries(stageLabels).map(([value, label]) => ({ label, value }))
const lifecycleOpts = Object.entries(filterTypeMap).map(([value, item]) => ({ label: item.label, value }))
const orderStatusLabels = { pending: '进行中', in_progress: '进行中', paused: '已暂停', terminated: '已终止', completed: '结案完成' }
const statusOpts = Object.entries(orderStatusLabels).map(([value, label]) => ({ label, value }))
const orderRowClassName = row => row.status === 'completed' ? 'completed-order-row' : ''

const activeFilter = computed(() => {
  if (stageNodeFilter.value && stageScope.value === 'history') return { label: `阶段历史：${phaseLabels[stageNodeFilter.value] || nodeLabels[stageNodeFilter.value]}` }
  if (statusFilter.value) return { label: `订单状态：${orderStatusLabels[statusFilter.value] || statusFilter.value}` }
  if (!filterType.value) return null
  return filterTypeMap[filterType.value] || null
})

const columns = [
  {
    title: '询案号 / 立项号',
    key: 'order_meta',
    width: 220,
    render(row) {
      return h('div', { class: 'order-meta' }, [
        h('div', { class: 'order-line inquiry' }, `询案号：${row.inquiry_no || '待填写'}`),
        h('div', { class: 'order-line project' }, `立项号：${row.project_no || '待补充'}`),
      ])
    },
  },
  { title: '客户', key: 'customer_name', width: 120, ellipsis: { tooltip: true } },
  {
    title: '客户等级',
    key: 'customer_level',
    width: 120,
    render: row => row.customer_level || '—',
  },
  {
    title: '数量',
    key: 'quantity',
    width: 120,
    render: row => row.quantity ?? '—',
  },
  {
    title: '当前阶段',
    key: 'current_node_id',
    width: 120,
    render(row) {
      return h(NTag, { class: ['phase-tag', phaseClass(row.current_node_id)], size: 'small', bordered: false }, { default: () => phaseLabels[row.current_node_id] || nodeLabels[row.current_node_id] || '未分配阶段' })
    },
  },
  {
    title: '当前节点',
    key: 'current_stage_code',
    width: 120,
    ellipsis: { tooltip: true },
    render: row => stageLabels[row.current_stage_code] || nodeLabels[row.current_node_id] || '待处理',
  },
  {
    title: '命中阶段',
    key: 'stage_match_status',
    width: 130,
    render(row) {
      if (!row.stage_match_status) return '—'
      const labels = { completed: '已完成', in_progress: '进行中', skipped: '已跳过' }
      const types = { completed: 'success', in_progress: 'info', skipped: 'warning' }
      return h(NTag, { size: 'small', type: types[row.stage_match_status] || 'default' }, { default: () => `${phaseLabels[row.stage_match_node] || '阶段'}：${labels[row.stage_match_status] || row.stage_match_status}` })
    },
  },
  {
    title: '当前处理人',
    key: 'handler',
    width: 120,
    render(row) {
      return row.current_handler_name || row.handler_name || '待配置'
    },
  },
  {
    title: '状态',
    key: 'status',
    width: 120,
    render(row) {
      return h(NTag, { class: 'lifecycle', type: lifecycleType(row.status), size: 'small', bordered: false }, { default: () => lifecycleLabel(row.status) })
    },
  },
  {
    title: '创建人',
    key: 'creator_name',
    width: 120,
    render: row => row.creator_name || '—',
  },
  {
    title: '创建时间',
    key: 'created_at',
    width: 165,
    render: row => formatDateTime(row.created_at),
  },
  {
    title: '更新时间',
    key: 'updated_at',
    width: 165,
    render: row => formatDateTime(row.updated_at),
  },
  {
    title: '操作',
    key: 'actions',
    width: 80,
    render(row) {
      return h(NButton, { size: 'small', type: 'primary', onClick: () => openDetail(row.id) }, { default: () => '详情' })
    },
  },
]

function phaseClass(nodeId) {
  return `phase-${nodeId || 1}`
}

function lifecycleLabel(status) {
  return ({ pending: '进行中', approved: '进行中', in_progress: '进行中', paused: '已暂停', terminated: '已终止', completed: '结案完成', rejected: '已驳回' })[status] || status || '进行中'
}

function lifecycleType(status) {
  if (status === 'completed') return 'success'
  if (status === 'paused') return 'warning'
  if (status === 'terminated' || status === 'rejected') return 'error'
  return 'success'
}

function asPositiveInteger(value, fallback) {
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback
}

function listQuery(state = {}) {
  return Object.fromEntries(Object.entries({
    filter_type: state.filterType,
    status: state.statusFilter,
    stage_node: state.stageNodeFilter,
    stage_scope: state.stageScope,
    search: state.search,
    node: state.nodeFilter,
    stage: state.stageFilter,
    handler: state.handlerFilter,
    page: state.page,
    page_size: state.pageSize,
  }).filter(([, value]) => value !== undefined && value !== null && value !== ''))
}

function updateListContext(changes) {
  const state = {
    filterType: filterType.value,
    statusFilter: statusFilter.value,
    stageNodeFilter: stageNodeFilter.value,
    stageScope: stageScope.value,
    search: search.value,
    nodeFilter: nodeFilter.value,
    stageFilter: stageFilter.value,
    handlerFilter: handlerFilter.value,
    page: page.value,
    pageSize: pageSize.value,
    ...changes,
  }
  router.replace({ query: listQuery(state) })
}

function openDetail(id) {
  const returnTo = orderListReturnPath({
    filterType: filterType.value,
    statusFilter: statusFilter.value,
    stageNodeFilter: stageNodeFilter.value,
    stageScope: stageScope.value,
    search: search.value,
    nodeFilter: nodeFilter.value,
    stageFilter: stageFilter.value,
    handlerFilter: handlerFilter.value,
    page: page.value,
    pageSize: pageSize.value,
  })
  router.push(orderDetailLocation(id, returnTo))
}

async function fetchData() {
  loading.value = true
  try {
    const response = await listOrders({
      page: page.value,
      page_size: pageSize.value,
      node: nodeFilter.value,
      stage: stageFilter.value,
      handler: handlerFilter.value,
      search: search.value || undefined,
      filter_type: filterType.value || undefined,
      status: statusFilter.value || undefined,
      stage_node: stageNodeFilter.value || undefined,
      stage_scope: stageScope.value || undefined,
    })
    orders.value = response.data.items
    total.value = response.data.total
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: total.value }
  } catch (error) {
    orders.value = []
    total.value = 0
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: 0 }
    message.error(error.response?.data?.detail || '订单查询失败，请检查数据库迁移状态')
  } finally {
    loading.value = false
  }
}

function clearFilter() {
  router.replace({ query: {} })
}

watch(() => route.fullPath, () => {
  filterType.value = typeof route.query.filter_type === 'string' ? route.query.filter_type : null
  statusFilter.value = typeof route.query.status === 'string' ? route.query.status : null
  stageNodeFilter.value = route.query.stage_node ? asPositiveInteger(route.query.stage_node, null) : null
  stageScope.value = typeof route.query.stage_scope === 'string' ? route.query.stage_scope : null
  search.value = typeof route.query.search === 'string' ? route.query.search : ''
  nodeFilter.value = route.query.node ? asPositiveInteger(route.query.node, null) : null
  stageFilter.value = typeof route.query.stage === 'string' ? route.query.stage : null
  handlerFilter.value = route.query.handler ? asPositiveInteger(route.query.handler, null) : null
  page.value = asPositiveInteger(route.query.page, 1)
  pageSize.value = asPositiveInteger(route.query.page_size, 20)
  fetchData()
}, { immediate: true })

onMounted(async () => {
  try {
    const response = await getOrderFilterOptions()
    handlerOpts.value = response.data.handlers.map((handler) => ({ label: handler.name, value: handler.id }))
  } catch {
    handlerOpts.value = []
  }
})
</script>

<style scoped>
.order-list-page { width: 100%; max-width: none; margin: 0; }
.page-heading { display: flex; align-items: end; justify-content: space-between; gap: 18px; margin: 4px 0 20px; }
.page-heading h1 { margin: 0; color: #17253a; font-size: 26px; font-weight: 780; }
.page-heading p { margin: 7px 0 0; color: #71819a; font-size: 13px; }
.active-filter { display: flex; align-items: center; gap: 8px; margin: 0 0 12px; color: #71819a; font-size: 13px; }
.filter-bar { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)) minmax(0, 1.3fr); gap: 10px; margin-bottom: 16px; }
.filter-bar :deep(.n-base-selection) { min-height: 37px; border-color: #dfe6ef; border-radius: 7px; background: #fff; }
.search-filter :deep(.n-input) { min-height: 37px; border-color: #dfe6ef; border-radius: 7px; background: #fff; }
.order-list-card { overflow: hidden; border: 1px solid #e2e8f0; border-radius: 14px; background: #fff; box-shadow: 0 12px 30px rgba(30, 52, 82, .07); }
.order-list-card :deep(.n-card__content) { padding: 20px; }
.order-list-card :deep(.n-data-table-wrapper) { overflow-x: auto; }
.order-list-card :deep(.n-data-table-table) { min-width: 1590px; table-layout: fixed; }
.order-list-card :deep(.n-data-table-th) { height: 44px; color: #677991; font-size: 12px; font-weight: 600; background: #f7f9fc; }
.order-list-card :deep(.n-data-table-td) { height: 84px; padding: 12px; color: #223047; font-size: 13px; border-bottom-color: #e7edf4; vertical-align: middle; }
.order-list-card :deep(.n-data-table-th:not(:first-child)), .order-list-card :deep(.n-data-table-td:not(:first-child)) { border-left: 1px solid #f0f3f7; }
.order-list-card :deep(.n-data-table-tr:hover .n-data-table-td) { background: #f7fbff; }
.order-list-card :deep(.n-data-table-tr.completed-order-row .n-data-table-td) { background: #effaf3; }
.order-list-card :deep(.n-data-table-tr.completed-order-row:hover .n-data-table-td) { background: #e3f6ea; }
.order-list-card :deep(.n-data-table-pagination) { margin-top: 18px; }
.order-line { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; line-height: 1.5; }
.order-line.inquiry { color: #223047; font-size: 13px; }
.order-line.project { margin-top: 5px; color: #71819a; font-size: 12px; }
.phase-tag, .lifecycle { display: inline-flex; align-items: center; min-height: 24px; padding: 0 9px; border-radius: 4px; font-size: 12px; font-weight: 500; }
.phase-tag { color: #2666a8; background: #eef4fb; }
.lifecycle { color: #158260; background: #e7f7f0; font-weight: 600; }
@media (max-width: 1050px) { .filter-bar { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 680px) { .page-heading { align-items: flex-start; flex-direction: column; }.filter-bar { grid-template-columns: 1fr 1fr; }.search-filter { grid-column: 1 / -1; }.order-list-card :deep(.n-card__content) { padding: 12px; } }
@media (max-width: 440px) { .filter-bar { grid-template-columns: 1fr; }.search-filter { grid-column: auto; } }
</style>

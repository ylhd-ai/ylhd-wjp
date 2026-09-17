<template>
  <n-card title="询案发起历史" class="page-card">
    <n-space vertical size="large">
      <n-space align="center" wrap>
        <n-input
          v-model:value="search"
          clearable
          placeholder="搜索询案号或客户名称"
          style="width: 240px"
          @keyup.enter="updateHistoryContext({ page: 1 })"
        />
        <n-select
          v-model:value="status"
          clearable
          :options="statusOptions"
          placeholder="订单状态"
          style="width: 150px"
        />
        <n-date-picker
          v-model:value="dateRange"
          type="daterange"
          clearable
          style="width: 260px"
        />
        <n-button type="primary" @click="updateHistoryContext({ page: 1 })">查询</n-button>
      </n-space>

      <n-alert v-if="errorMessage" type="error" :show-icon="true">
        {{ errorMessage }}
      </n-alert>
      <OrderTable
        :columns="columns"
        :data="items"
        :pagination="pagination"
        :loading="loading"
        @page-change="(value) => updateHistoryContext({ page: value })"
        @page-size-change="(value) => updateHistoryContext({ pageSize: value, page: 1 })"
      />
    </n-space>
  </n-card>
</template>

<script setup>
import { ref, h, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NCard, NSpace, NInput, NSelect, NDatePicker, NButton, NAlert, NTag } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { entryHistory } from '../api/orders'
import { nodeLabels } from '../utils/constants'
import { formatDateTime } from '../utils/time'
import { orderDetailLocation } from '../utils/order-navigation'

const router = useRouter()
const route = useRoute()
const items = ref([])
const loading = ref(false)
const errorMessage = ref('')
const search = ref('')
const status = ref(null)
const dateRange = ref(null)
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const pagination = ref({ page: 1, pageSize: 20, itemCount: 0, showSizePicker: true, pageSizes: [10, 20, 50] })

const statusOptions = [
  { label: '进行中', value: 'in_progress' },
  { label: '待处理', value: 'pending' },
  { label: '已暂停', value: 'paused' },
  { label: '已终止', value: 'terminated' },
  { label: '已驳回', value: 'rejected' },
  { label: '已完成', value: 'completed' },
]
const statusText = { in_progress: '进行中', pending: '待处理', paused: '已暂停', terminated: '已终止', rejected: '已驳回', completed: '已完成' }
const statusType = { in_progress: 'info', pending: 'warning', paused: 'warning', terminated: 'error', rejected: 'error', completed: 'success' }

function normalizeLifecycleStatus(value) {
  return String(value || '').trim().toLowerCase().replace(/[\s-]+/g, '_')
}

function entryStatusLabel(value) {
  return statusText[value] || '待处理'
}

const columns = [
  {
    title: '询案号',
    key: 'inquiry_no',
    width: 180,
    render(row) {
      return h(NButton, { text: true, type: 'default', class: 'table-link', onClick: () => openDetail(row.id) }, { default: () => row.inquiry_no || '-' })
    },
  },
  { title: '客户名称', key: 'customer_name', minWidth: 140 },
  { title: '录入人', key: 'creator_name', width: 110, render: row => row.creator_name || '-' },
  {
    title: '当前节点',
    key: 'current_node_id',
    width: 130,
    render: row => h(NTag, { type: 'info', size: 'small' }, { default: () => nodeLabels[row.current_node_id] || `节点${row.current_node_id}` }),
  },
  {
    title: '状态',
    key: 'status',
    width: 100,
    render: row => {
      const status = normalizeLifecycleStatus(row.status)
      return h(NTag, { type: statusType[status] || 'default', size: 'small' }, { default: () => entryStatusLabel(normalizeLifecycleStatus(row.status)) })
    },
  },
  { title: '录入时间', key: 'created_at', width: 170, render: row => formatDateTime(row.created_at) },
  { title: '操作', key: 'actions', width: 80, render: row => h(NButton, { size: 'small', onClick: () => openDetail(row.id) }, { default: () => '查看' }) },
]

function openDetail(id) {
  router.push(orderDetailLocation(id, route.fullPath))
}

function asPositiveInteger(value, fallback) {
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback
}

function historyQuery(state = {}) {
  const [start, end] = state.dateRange || []
  return Object.fromEntries(Object.entries({
    search: state.search,
    status: state.status,
    start_time: start,
    end_time: end,
    page: state.page,
    page_size: state.pageSize,
  }).filter(([, value]) => value !== undefined && value !== null && value !== ''))
}

function updateHistoryContext(changes) {
  const state = {
    search: search.value,
    status: status.value,
    dateRange: dateRange.value,
    page: page.value,
    pageSize: pageSize.value,
    ...changes,
  }
  router.replace({ query: historyQuery(state) })
}

function buildParams() {
  const params = { page: page.value, page_size: pageSize.value }
  if (search.value) params.search = search.value
  if (status.value) params.status = status.value
  if (dateRange.value?.length === 2) {
    params.start_date = new Date(dateRange.value[0]).toISOString()
    params.end_date = new Date(dateRange.value[1] + 24 * 60 * 60 * 1000).toISOString()
  }
  return params
}

async function fetchData() {
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await entryHistory(buildParams())
    items.value = response.data.items || []
    total.value = response.data.total || 0
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: total.value }
  } catch (error) {
    errorMessage.value = error.response?.data?.detail || '询案发起历史加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

watch(() => route.fullPath, () => {
  search.value = typeof route.query.search === 'string' ? route.query.search : ''
  status.value = typeof route.query.status === 'string' ? route.query.status : null
  const start = asPositiveInteger(route.query.start_time, null)
  const end = asPositiveInteger(route.query.end_time, null)
  dateRange.value = start && end ? [start, end] : null
  page.value = asPositiveInteger(route.query.page, 1)
  pageSize.value = asPositiveInteger(route.query.page_size, 20)
  fetchData()
}, { immediate: true })
</script>

<style scoped>
.page-card { min-height: 520px; }
</style>

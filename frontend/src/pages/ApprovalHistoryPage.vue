<template>
  <n-card title="审批历史" class="page-card">
    <n-alert v-if="errorMessage" type="error" :show-icon="true" class="page-alert">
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
  </n-card>
</template>

<script setup>
import { ref, h, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NCard, NAlert, NButton, NTag } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { myApprovalHistory } from '../api/orders'
import { nodeLabels } from '../utils/constants'
import { formatDateTime } from '../utils/time'
import { orderDetailLocation } from '../utils/order-navigation'

const router = useRouter()
const route = useRoute()
const items = ref([])
const loading = ref(false)
const errorMessage = ref('')
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const pagination = ref({ page: 1, pageSize: 20, itemCount: 0, showSizePicker: true, pageSizes: [10, 20, 50] })

const columns = [
  {
    title: '立项号',
    key: 'project_no',
    width: 150,
    align: 'left',
    render(row) {
      return h(NButton, { text: true, type: 'default', class: 'table-link', onClick: () => openDetail(row.order_id) }, { default: () => row.project_no || '暂无立项号' })
    },
  },
  { title: '询案号', key: 'inquiry_no', width: 150, align: 'left', render: row => row.inquiry_no || '暂无询案号' },
  { title: '客户名称', key: 'customer_name', width: 150, align: 'left', ellipsis: { tooltip: true } },
  {
    title: '审批节点',
    key: 'node_name',
    width: 150,
    align: 'left',
    ellipsis: { tooltip: true },
    render: row => row.node_name || nodeLabels[row.node_id] || `节点${row.node_id}`,
  },
  {
    title: '审批级别',
    key: 'level_name',
    width: 150,
    align: 'left',
    ellipsis: { tooltip: true },
    render: row => row.level_order ? `第 ${row.level_order} 级${row.level_name ? ` · ${row.level_name}` : ''}` : '历史记录 / 未分级',
  },
  { title: '审批人', key: 'approver_name', width: 110, align: 'center', render: row => row.approver_name || '-' },
  {
    title: '结果',
    key: 'action',
    width: 90,
    align: 'center',
    render: row => h(NTag, { type: row.action === 'approve' ? 'success' : 'error', size: 'small' }, { default: () => row.action === 'approve' ? '通过' : '驳回' }),
  },
  { title: '审批意见', key: 'comment', width: 220, align: 'center', ellipsis: { tooltip: true }, render: row => row.comment || '-' },
  { title: '审批时间', key: 'created_at', width: 175, align: 'center', render: row => formatDateTime(row.created_at) },
  { title: '操作', key: 'actions', width: 80, align: 'center', render: row => h(NButton, { size: 'small', onClick: () => openDetail(row.order_id) }, { default: () => '查看' }) },
]

function asPositiveInteger(value, fallback) {
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback
}

function updateHistoryContext(changes) {
  router.replace({ query: {
    page: changes.page ?? page.value,
    page_size: changes.pageSize ?? pageSize.value,
  } })
}

function openDetail(id) {
  router.push(orderDetailLocation(id, route.fullPath))
}

async function fetchData() {
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await myApprovalHistory({ page: page.value, page_size: pageSize.value })
    const payload = response.data
    items.value = Array.isArray(payload) ? payload : (payload.items || [])
    total.value = Array.isArray(payload) ? items.value.length : (payload.total || 0)
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: total.value }
  } catch (error) {
    errorMessage.value = error.response?.data?.detail || '审批历史加载失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

watch(() => route.fullPath, () => {
  page.value = asPositiveInteger(route.query.page, 1)
  pageSize.value = asPositiveInteger(route.query.page_size, 20)
  fetchData()
}, { immediate: true })
</script>

<style scoped>
.page-card { min-height: 520px; }
.page-alert { margin-bottom: 16px; }
</style>

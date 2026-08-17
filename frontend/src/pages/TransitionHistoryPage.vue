<template>
  <n-card title="流转历史" class="page-card">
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
import { NCard, NAlert, NButton, NTag, useMessage } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { myTransitionHistory } from '../api/orders'
import { formatDateTime } from '../utils/time'
import { orderDetailLocation } from '../utils/order-navigation'

const router = useRouter()
const route = useRoute()
const message = useMessage()
const items = ref([])
const loading = ref(false)
const errorMessage = ref('')
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const pagination = ref({ page: 1, pageSize: 20, itemCount: 0, showSizePicker: true, pageSizes: [10, 20, 50] })

const columns = [
  { title: '立项号', key: 'project_no', width: 150, align: 'left', render: row => row.project_no || '暂无立项号' },
  { title: '询案号', key: 'inquiry_no', width: 150, align: 'left', render: row => row.inquiry_no || '暂无询案号' },
  { title: '客户名称', key: 'customer_name', width: 150, align: 'left', ellipsis: { tooltip: true } },
  { title: '流转节点', key: 'stage_name', width: 150, align: 'left', ellipsis: { tooltip: true } },
  { title: '操作人', key: 'operator_name', width: 110, align: 'center', render: row => row.operator_name || '-' },
  {
    title: '结果', key: 'action', width: 100, align: 'center',
    render: row => h(NTag, { type: row.action === 'stage_complete' ? 'success' : 'error', size: 'small' }, { default: () => row.action === 'stage_complete' ? '资料完成' : '资料驳回' }),
  },
  { title: '操作意见', key: 'comment', width: 220, align: 'center', ellipsis: { tooltip: true }, render: row => row.action === 'stage_reject' ? (row.comment || '-') : '-' },
  { title: '操作时间', key: 'created_at', width: 175, align: 'center', render: row => formatDateTime(row.created_at) },
  { title: '操作', key: 'actions', width: 80, align: 'center', render: row => h(NButton, { size: 'small', onClick: () => openDetail(row.order_id) }, { default: () => '查看' }) },
]

function asPositiveInteger(value, fallback) {
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback
}

function updateHistoryContext(changes) {
  router.replace({ query: { page: changes.page ?? page.value, page_size: changes.pageSize ?? pageSize.value } })
}

function openDetail(id) {
  router.push(orderDetailLocation(id, route.fullPath)).catch(() => {
    message.warning('当前询案已流转至后续节点，您暂无详情查看权限，可在流转历史查看本人操作记录。')
  })
}

async function fetchData() {
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await myTransitionHistory({ page: page.value, page_size: pageSize.value })
    const payload = response.data
    items.value = payload.items || []
    total.value = payload.total || 0
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: total.value }
  } catch (error) {
    errorMessage.value = error.response?.data?.detail || '流转历史加载失败，请稍后重试'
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

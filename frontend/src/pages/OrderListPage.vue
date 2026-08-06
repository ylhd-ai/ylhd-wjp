<template>
  <n-card title="订单管理" class="page-card">
    <n-space vertical size="large">
      <n-space v-if="activeFilter" align="center">
        <n-tag type="info" closable @close="clearFilter">{{ activeFilter.label }}</n-tag>
      </n-space>
      <n-space>
        <n-input v-model:value="search" placeholder="搜索订单号/客户..." clearable style="width:240px" @input="updateListContext({ search: search, page: 1 })" />
        <n-select v-model:value="nodeFilter" :options="nodeOpts" placeholder="筛选节点" clearable style="width:180px" @update:value="updateListContext({ node: nodeFilter, page: 1 })" />
      </n-space>
      <OrderTable :columns="columns" :data="orders" :pagination="pagination" :loading="loading"
        @page-change="(p) => updateListContext({ page: p })" @page-size-change="(s) => updateListContext({ pageSize: s, page: 1 })" />
    </n-space>
  </n-card>
</template>

<script setup>
import { ref, h, computed, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NCard, NSpace, NInput, NSelect, NButton, NTag } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { listOrders } from '../api/orders'
import { formatDateTime } from '../utils/time'
import { nodeLabels, filterTypeMap } from '../utils/constants'
import { orderDetailLocation, orderListReturnPath } from '../utils/order-navigation'

const router = useRouter()
const route = useRoute()
const orders = ref([])
const loading = ref(false)
const search = ref('')
const nodeFilter = ref(null)
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const filterType = ref(null)
const pagination = ref({ page: 1, pageSize: 20, itemCount: 0, showSizePicker: true, pageSizes: [10, 20, 50] })
const nodeOpts = [1, 2, 3, 4, 5, 6].map(i => ({ label: nodeLabels[i], value: i }))

const activeFilter = computed(() => {
  if (!filterType.value) return null
  return filterTypeMap[filterType.value] || null
})

const columns = [
  { title: '订单号', key: 'order_no', width: 180 },
  { title: '客户', key: 'customer_name', width: 140 },
  { title: '金额', key: 'amount', width: 120, render(r) { return (r.amount || 0).toLocaleString() } },
  { title: '当前节点', key: 'current_node_id', width: 120, render(r) { const label = r.current_node_id ? (nodeLabels[r.current_node_id] || r.current_node_id) : '-'; return h(NTag, { type: 'info', size: 'small' }, { default: () => label }) } },
  { title: '创建时间', key: 'created_at', width: 170, render(r) { return formatDateTime(r.created_at) } },
  { title: '操作', key: 'actions', width: 80, render(r) { return h(NButton, { size: 'small', onClick: () => openDetail(r.id) }, { default: () => '详情' }) } }
]

function asPositiveInteger(value, fallback) {
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback
}

function listQuery(state = {}) {
  return Object.fromEntries(Object.entries({
    filter_type: state.filterType,
    search: state.search,
    node: state.nodeFilter,
    page: state.page,
    page_size: state.pageSize,
  }).filter(([, value]) => value !== undefined && value !== null && value !== ''))
}

function updateListContext(changes) {
  const state = {
    filterType: filterType.value,
    search: search.value,
    nodeFilter: nodeFilter.value,
    page: page.value,
    pageSize: pageSize.value,
    ...changes,
  }
  router.replace({ query: listQuery(state) })
}

function openDetail(id) {
  const returnTo = orderListReturnPath({
    filterType: filterType.value,
    search: search.value,
    nodeFilter: nodeFilter.value,
    page: page.value,
    pageSize: pageSize.value,
  })
  router.push(orderDetailLocation(id, returnTo))
}

async function fetchData() {
  loading.value = true
  try {
    const res = await listOrders({
      page: page.value,
      page_size: pageSize.value,
      node: nodeFilter.value,
      search: search.value || undefined,
      filter_type: filterType.value || undefined,
    })
    orders.value = res.data.items
    total.value = res.data.total
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: total.value }
  } finally {
    loading.value = false
  }
}

function clearFilter() {
  router.replace({ query: {} })
}

watch(() => route.fullPath, () => {
  filterType.value = typeof route.query.filter_type === 'string' ? route.query.filter_type : null
  search.value = typeof route.query.search === 'string' ? route.query.search : ''
  nodeFilter.value = route.query.node ? asPositiveInteger(route.query.node, null) : null
  page.value = asPositiveInteger(route.query.page, 1)
  pageSize.value = asPositiveInteger(route.query.page_size, 20)
  fetchData()
}, { immediate: true })
</script>

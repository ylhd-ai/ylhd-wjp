<template>
  <n-card title="订单管理">
    <n-space vertical size="large">
      <n-space><n-input v-model:value="search" placeholder="搜索订单号/客户..." clearable style="width:240px" @input="fetchData" />
        <n-select v-model:value="statusFilter" :options="statusOpts" placeholder="筛选状态" clearable style="width:140px" @update:value="fetchData" />
        <n-select v-model:value="nodeFilter" :options="nodeOpts" placeholder="筛选节点" clearable style="width:180px" @update:value="fetchData" />
      </n-space>
      <OrderTable :columns="columns" :data="orders" :pagination="pagination" :loading="loading"
        @page-change="(p) => { page = p; fetchData() }" @page-size-change="(s) => { pageSize = s; fetchData() }" />
    </n-space>
  </n-card>
</template>
<script setup>
import { ref, h, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NCard, NSpace, NInput, NSelect, NButton } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { listOrders } from '../api/orders'
const router = useRouter()
const orders = ref([]); const loading = ref(false); const search = ref(''); const statusFilter = ref(null); const nodeFilter = ref(null)
const page = ref(1); const pageSize = ref(20); const total = ref(0)
const pagination = ref({ page: 1, pageSize: 20, itemCount: 0, showSizePicker: true, pageSizes: [10, 20, 50] })
const statusOpts = [{ label: '待审批', value: 'pending' }, { label: '已通过', value: 'approved' }, { label: '已完成', value: 'completed' }]
const nodeOpts = [1,2,3,4,5,6].map(i => ({ label: `节点 ${i}`, value: i }))
const columns = [
  { title: '订单号', key: 'order_no', width: 160, render(r) { return h(NButton, { text: true, onClick: () => router.push(`/orders/${r.id}`) }, { default: () => r.order_no }) } },
  { title: '客户', key: 'customer_name', width: 140 },
  { title: '金额', key: 'amount', width: 120, render(r) { return (r.amount || 0).toLocaleString() } },
  { title: '当前节点', key: 'current_node_id', width: 100 },
  { title: '状态', key: 'status', width: 100 },
  { title: '创建时间', key: 'created_at', width: 180, render(r) { return r.created_at?.slice(0, 16) || '-' } }
]
async function fetchData() {
  loading.value = true
  try {
    const res = await listOrders({ page: page.value, page_size: pageSize.value, status: statusFilter.value, node: nodeFilter.value, search: search.value || undefined })
    orders.value = res.data.items; total.value = res.data.total
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: total.value }
  } finally { loading.value = false }
}
onMounted(fetchData)
</script>

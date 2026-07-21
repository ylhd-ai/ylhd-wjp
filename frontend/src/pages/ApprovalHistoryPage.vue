<template>
  <n-card title="审批历史">
    <OrderTable :columns="columns" :data="orders" :pagination="pagination" :loading="loading"
      @page-change="(p) => { page = p; fetch() }" @page-size-change="(s) => { pageSize = s; fetch() }" />
  </n-card>
</template>
<script setup>
import { ref, onMounted, h } from 'vue'
import { useRouter } from 'vue-router'
import { NCard, NButton } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { listOrders } from '../api/orders'
const router = useRouter()
const orders = ref([]); const loading = ref(false); const page = ref(1); const pageSize = ref(20); const total = ref(0)
const pagination = ref({ page: 1, pageSize: 20, itemCount: 0, showSizePicker: true, pageSizes: [10, 20, 50] })
const columns = [
  { title: '订单号', key: 'order_no', width: 160, render(r) { return h(NButton, { text: true, onClick: () => router.push(`/orders/${r.id}`) }, { default: () => r.order_no }) } },
  { title: '客户', key: 'customer_name', width: 140 },
  { title: '金额', key: 'amount', width: 120, render(r) { return (r.amount || 0).toLocaleString() } },
  { title: '当前节点', key: 'current_node_id', width: 100 },
  { title: '状态', key: 'status', width: 100 },
  { title: '创建时间', key: 'created_at', width: 180, render(r) { return r.created_at?.slice(0, 16) || '-' } }
]
async function fetch() {
  loading.value = true
  try {
    const res = await listOrders({ page: page.value, page_size: pageSize.value })
    orders.value = res.data.items; total.value = res.data.total
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: total.value }
  } finally { loading.value = false }
}
onMounted(fetch)
</script>

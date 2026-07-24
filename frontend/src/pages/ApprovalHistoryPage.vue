<template>
  <n-card title="审批历史">
    <OrderTable :columns="columns" :data="orders" :pagination="pagination" :loading="loading"
      @page-change="(p) => { page = p; fetch() }" @page-size-change="(s) => { pageSize = s; fetch() }" />
  </n-card>
</template>
<script setup>
import { ref, onMounted, watch, h } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NCard, NButton, NTag } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { listOrders } from '../api/orders'
import { formatDateTime } from '../utils/time'

const router = useRouter()
const route = useRoute()
const orders = ref([]); const loading = ref(false); const page = ref(1); const pageSize = ref(20); const total = ref(0)
const pagination = ref({ page: 1, pageSize: 20, itemCount: 0, showSizePicker: true, pageSizes: [10, 20, 50] })

const statusMap = { pending: '待审批', approved: '已通过', rejected: '已驳回', completed: '已完成' }

const nodeLabels2 = { 1: '订单录入', 2: '技术评审', 3: '生产排期', 4: '生产执行', 5: '质检验收', 6: '尾款结清' }
const columns = [
  { title: '订单号', key: 'order_no', width: 160, render(r) { return h(NButton, { text: true, onClick: () => router.push('/orders/' + r.id) }, { default: () => r.order_no }) } },
  { title: '客户', key: 'customer_name', width: 140 },
  { title: '金额', key: 'amount', width: 120, render(r) { return (r.amount || 0).toLocaleString() } },
  { title: '审批节点', key: 'approval_node_id', width: 120, render(r) { return nodeLabels2[r.approval_node_id] || r.approval_node_id || '-' } },
  { title: '操作', key: 'approval_action', width: 80, render(r) { return h(NTag, { type: r.approval_action === 'approve' ? 'success' : 'error', size: 'small' }, { default: () => r.approval_action === 'approve' ? '通过' : '驳回' }) } },
  { title: '审批时间', key: 'approval_at', width: 180, render(r) { return formatDateTime(r.approval_at) } }
]

async function fetch() {
  loading.value = true
  try {
    const res = await listOrders({ page: page.value, page_size: pageSize.value, my_approvals: true })
    orders.value = res.data.items
    total.value = res.data.total
    pagination.value = { ...pagination.value, page: page.value, pageSize: pageSize.value, itemCount: total.value }
  } finally { loading.value = false }
}

onMounted(fetch)
watch(() => route.path, (val) => { if (val === '/approval-history') fetch() })
</script>

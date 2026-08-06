<template>
  <n-card title="我的审批" class="page-card">
    <n-spin :show="loading">
      <n-space vertical size="medium">
        <ApprovalCard v-for="item in items" :key="item.id" :order="item" :wait-minutes="item._wait || 0" @click="goDetail(item.id)" />
        <n-empty v-if="!loading && !items.length" :description="emptyApprovalDescription" />
      </n-space>
    </n-spin>
  </n-card>
</template>
<script>
export const emptyApprovalDescription = '暂无待审批订单，仅显示当前级别分配给您的订单'
</script>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NCard, NSpin, NSpace, NEmpty } from 'naive-ui'
import ApprovalCard from '../components/ApprovalCard.vue'
import { listOrders } from '../api/orders'
import { orderDetailLocation } from '../utils/order-navigation'

const router = useRouter()
const route = useRoute()
const items = ref([]); const loading = ref(true)

async function fetch() {
  loading.value = true
  try {
    const res = await listOrders({ status: 'pending', page_size: 100, my_nodes_only: true })
    items.value = res.data.items.map(o => ({ ...o, _wait: calcWait(o.created_at) }))
  } finally { loading.value = false }
}

function calcWait(created) {
  if (!created) return 0
  return Math.floor((Date.now() - new Date(created + 'Z').getTime()) / 60000)
}

function goDetail(id) { router.push(orderDetailLocation(id, route.fullPath)) }

onMounted(fetch)
// Re-fetch when coming back from detail page (if component is reused)
watch(() => route.path, (val) => { if (val === '/approval') fetch() })
</script>

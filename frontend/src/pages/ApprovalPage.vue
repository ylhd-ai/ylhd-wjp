<template>
  <n-card title="我的待办" class="page-card">
    <n-spin :show="loading">
      <n-space vertical size="medium">
        <n-card v-for="item in items" :key="item.id" size="small" class="task-card" :class="item.task_type">
          <n-space justify="space-between" align="center">
            <n-space vertical size="small">
              <n-space align="center">
                <n-tag :type="item.task_type === 'material' ? 'info' : 'warning'">{{ item.task_type === 'material' ? '资料待办' : '审批待办' }}</n-tag>
                <n-text strong>{{ item.inquiry_no || item.order_no }} · {{ item.stage_name }}</n-text>
              </n-space>
              <n-text depth="3">客户：{{ item.customer_name }} · 到达时间：{{ formatDateTime(item.arrived_at) }}</n-text>
              <n-text v-if="item.project_no_required" type="error">本节点必须填写立项号后才能流转</n-text>
            </n-space>
            <n-button type="primary" @click="goDetail(item.order_id)">{{ item.task_type === 'material' ? '处理资料' : '处理审批' }}</n-button>
          </n-space>
        </n-card>
        <n-empty v-if="!loading && !items.length" :description="emptyApprovalDescription" />
      </n-space>
    </n-spin>
  </n-card>
</template>

<script>
export const emptyApprovalDescription = '暂无待办；资料节点与当前级别审批都会在这里显示'
</script>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NCard, NSpin, NSpace, NEmpty, NTag, NText, NButton } from 'naive-ui'
import { myWorkflowTasks } from '../api/orders'
import { orderDetailLocation } from '../utils/order-navigation'
import { formatDateTime } from '../utils/time'

const router = useRouter()
const route = useRoute()
const items = ref([])
const loading = ref(true)

async function fetch() {
  loading.value = true
  try {
    const res = await myWorkflowTasks()
    items.value = res.data.items
  } finally { loading.value = false }
}

function goDetail(id) { router.push(orderDetailLocation(id, route.fullPath)) }

onMounted(fetch)
watch(() => route.path, (value) => { if (value === '/approval') fetch() })
</script>

<style scoped>
.task-card { border-left: 4px solid #e3a008; }
.task-card.material { border-left-color: #2080f0; }
</style>

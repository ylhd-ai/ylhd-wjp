<template>
  <n-space vertical size="large">
    <StatsCards :data="summary" />
    <n-grid cols="2" x-gap="12">
      <n-grid-item>
        <n-card title="Node Distribution">
          <n-table :single-line="false" size="small">
            <thead><tr><th>Node</th><th>Orders</th></tr></thead>
            <tbody><tr v-for="d in nodeData" :key="d.node_label"><td>{{ d.node_label }}</td><td>{{ d.count }}</td></tr></tbody>
          </n-table>
        </n-card>
      </n-grid-item>
      <n-grid-item>
        <n-card title="Average Time (hours)">
          <n-table :single-line="false" size="small">
            <thead><tr><th>Node</th><th>Avg Hours</th></tr></thead>
            <tbody><tr v-for="d in avgTimeData" :key="d.node_label"><td>{{ d.node_label }}</td><td>{{ d.avg_hours?.toFixed(1) }}</td></tr></tbody>
          </n-table>
        </n-card>
      </n-grid-item>
    </n-grid>
  </n-space>
</template>
<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { NSpace, NGrid, NGridItem, NCard, NTable } from 'naive-ui'
import StatsCards from '../components/StatsCards.vue'
import { getSummary, getNodeDistribution, getAvgTime } from '../api/dashboard'

const summary = ref({ today_new: 0, pending_approval: 0, in_progress: 0, month_completed: 0 })
const nodeData = ref([])
const avgTimeData = ref([])
let timer = null

async function loadData() {
  try {
    const [s, d, a] = await Promise.all([getSummary(), getNodeDistribution(), getAvgTime()])
    summary.value = s.data
    nodeData.value = d.data
    avgTimeData.value = a.data
  } catch {}
}

onMounted(() => {
  loadData()
  timer = setInterval(loadData, 30000)
})
onUnmounted(() => { if (timer) clearInterval(timer) })
</script>
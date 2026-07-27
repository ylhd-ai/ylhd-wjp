<template>
  <n-space vertical size="large">
    <!-- 统计卡片 -->
    <StatsCards :data="summary" :trend="trend" @card-click="handleCardClick" />

    <!-- ECharts 图表区 -->
    <n-grid cols="2" x-gap="16">
      <n-grid-item>
        <n-card title="节点分布" size="small">
          <div ref="barRef" class="chart-box"></div>
        </n-card>
      </n-grid-item>
      <n-grid-item>
        <n-card title="各节点平均耗时" size="small">
          <div ref="lineRef" class="chart-box"></div>
        </n-card>
      </n-grid-item>
    </n-grid>
  </n-space>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { NSpace, NGrid, NGridItem, NCard } from 'naive-ui'
import * as echarts from 'echarts/core'
import { BarChart, LineChart } from 'echarts/charts'
import { TitleComponent, TooltipComponent, GridComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import StatsCards from '../components/StatsCards.vue'
import { getSummary, getNodeDistribution, getAvgTime, getTrend, ssePath } from '../api/dashboard'
import { useSSE } from '../hooks/useSSE'
import { useRouter } from 'vue-router'

echarts.use([BarChart, LineChart, TitleComponent, TooltipComponent, GridComponent, LegendComponent, CanvasRenderer])

const summary = ref({ today_new: 0, in_progress: 0, abnormal: 0, week_completed: 0, month_completed: 0 })
const trend = ref(null)
const nodeData = ref([])
const avgTimeData = ref([])

const barRef = ref(null)
const lineRef = ref(null)
let barChart = null
let lineChart = null
let pollTimer = null

const router = useRouter()

function handleCardClick(filterKey) {
  router.push({
    path: '/orders',
    query: { filter_type: filterKey },
  })
}

// 加载全量数据
async function loadAll() {
  try {
    const [s, d, a, t] = await Promise.all([
      getSummary(), getNodeDistribution(), getAvgTime(), getTrend().catch(() => ({ data: null })),
    ])
    summary.value = s.data
    nodeData.value = d.data
    avgTimeData.value = a.data
    trend.value = t.data
    updateCharts()
  } catch { /* 静默 */ }
}

// 节点名称映射
const nodeNames = { 1: '订单录入', 2: '技术评审', 3: '生产排期', 4: '生产执行', 5: '质检验收', 6: '尾款结清' }

function updateCharts() {
  if (barChart && nodeData.value.length) {
    barChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { top: 10, right: 20, bottom: 30, left: 50 },
      xAxis: {
        type: 'category',
        data: nodeData.value.map(d => d.node_label || nodeNames[d.node_id] || `节点${d.node_id}`),
        axisLabel: { rotate: 20 },
      },
      yAxis: { type: 'value', minInterval: 1 },
      series: [{
        type: 'bar',
        data: nodeData.value.map(d => d.count),
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: '#5470c6' }, { offset: 1, color: '#91cc75' },
          ]),
        },
        barWidth: '50%',
      }],
    }, { notMerge: true })
  }
  if (lineChart && avgTimeData.value.length) {
    lineChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { top: 10, right: 20, bottom: 30, left: 60 },
      xAxis: {
        type: 'category',
        data: avgTimeData.value.map(d => d.node_label || nodeNames[d.node_id] || `节点${d.node_id}`),
        axisLabel: { rotate: 20 },
      },
      yAxis: { type: 'value', name: '小时' },
      series: [{
        type: 'line',
        data: avgTimeData.value.map(d => d.avg_hours?.toFixed(1) || 0),
        smooth: true,
        symbol: 'circle',
        symbolSize: 8,
        areaStyle: { opacity: 0.15 },
        lineStyle: { color: '#fc8452', width: 2 },
        itemStyle: { color: '#fc8452' },
      }],
    }, { notMerge: true })
  }
}

// SSE 实时刷新（仅更新 summary）
useSSE(ssePath(), {
  onMessage(data) {
    if (data && data.today_new !== undefined) {
      summary.value = {
        today_new: data.today_new ?? summary.value.today_new,
        in_progress: data.in_progress ?? summary.value.in_progress,
        abnormal: data.abnormal ?? summary.value.abnormal,
        week_completed: data.week_completed ?? summary.value.week_completed,
        month_completed: data.month_completed ?? summary.value.month_completed,
      }
    }
  },
})

onMounted(async () => {
  await loadAll()
  await nextTick()
  if (barRef.value) barChart = echarts.init(barRef.value)
  if (lineRef.value) lineChart = echarts.init(lineRef.value)
  updateCharts()
  //  30s 兜底轮询
  pollTimer = setInterval(loadAll, 30000)
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
  window.removeEventListener('resize', handleResize)
  if (barChart) barChart.dispose()
  if (lineChart) lineChart.dispose()
})

function handleResize() {
  barChart?.resize()
  lineChart?.resize()
}

// trend 变化时重新渲染迷你图（StatsCards 内部处理）
watch(trend, () => {})
</script>

<style scoped>
.chart-box { width: 100%; height: 320px; }
</style>

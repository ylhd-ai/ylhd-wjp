<template>
  <n-space vertical size="large" class="dashboard-page">
    <div class="dashboard-heading">
      <div>
        <h1>运营总览</h1>
        <n-text depth="3">订单、审批和生产流程的综合监控</n-text>
      </div>
      <n-button type="primary" :loading="loading" @click="loadAll">刷新数据</n-button>
    </div>

    <n-alert v-if="errorMessage" type="error" :show-icon="true">
      {{ errorMessage }}
    </n-alert>

    <StatsCards :data="summary" :trend="trend" @card-click="handleCardClick" />

    <n-grid cols="1 s:2 m:3" responsive="screen" item-responsive x-gap="14" y-gap="14">
      <n-grid-item span="1">
        <n-card title="订单状态分布" class="dashboard-panel">
          <div ref="statusRef" class="chart-box chart-box--compact"></div>
        </n-card>
      </n-grid-item>
      <n-grid-item span="1">
        <n-card title="节点积压排行" class="dashboard-panel">
          <div ref="backlogRef" class="chart-box chart-box--compact"></div>
        </n-card>
      </n-grid-item>
      <n-grid-item span="1">
        <n-card title="近 30 天订单趋势" class="dashboard-panel">
          <div ref="trendRef" class="chart-box chart-box--compact"></div>
        </n-card>
      </n-grid-item>
    </n-grid>

    <n-grid cols="1 s:2" responsive="screen" item-responsive x-gap="14" y-gap="14">
      <n-grid-item span="1">
        <n-card title="交付风险订单" class="dashboard-panel">
          <n-data-table
            remote
            :columns="riskColumns"
            :data="riskOrders"
            :pagination="riskPagination"
            :bordered="false"
            :single-line="false"
            :loading="riskLoading"
            @update:page="handleRiskPage"
          />
        </n-card>
      </n-grid-item>
      <n-grid-item span="1">
        <n-card title="最近订单动态" class="dashboard-panel">
          <n-data-table
            remote
            :columns="activityColumns"
            :data="recentActivity"
            :pagination="activityPagination"
            :bordered="false"
            :single-line="false"
            :loading="activityLoading"
            @update:page="handleActivityPage"
          />
          <n-text depth="3" class="activity-retention">最近7天，共 {{ activityTotal }} 条动态</n-text>
        </n-card>
      </n-grid-item>
    </n-grid>

    <n-card title="各节点平均耗时" class="dashboard-panel">
      <div class="avg-time-grid">
        <div v-for="item in avgTimeData" :key="item.node_id" class="avg-time-row">
          <span class="avg-time-label">{{ item.node_label }}</span>
          <div class="avg-time-track">
            <span class="avg-time-fill" :class="{ warning: item.avg_hours > 24 }" :style="{ width: avgWidth(item.avg_hours) }"></span>
          </div>
          <strong>{{ Number(item.avg_hours || 0).toFixed(1) }} 小时</strong>
        </div>
        <n-empty v-if="!avgTimeData.length" description="暂无节点耗时数据" />
      </div>
    </n-card>
  </n-space>
</template>

<script setup>
import { ref, h, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  NAlert, NButton, NCard, NDataTable, NEmpty, NGrid, NGridItem, NSpace, NText, NTag,
} from 'naive-ui'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import StatsCards from '../components/StatsCards.vue'
import { getOverview, getSummary, getNodeDistribution, getAvgTime, getRiskOrders, getRecentActivity, ssePath } from '../api/dashboard'
import { useSSE } from '../hooks/useSSE'
import { formatDateTime } from '../utils/time'

echarts.use([BarChart, LineChart, PieChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])

const router = useRouter()
const loading = ref(false)
const errorMessage = ref('')
const summary = ref({
  today_new: 0,
  in_progress: 0,
  pending_approval: 0,
  abnormal: 0,
  month_amount: 0,
})
const trend = ref(null)
const statusData = ref([])
const nodeData = ref([])
const trendData = ref([])
const riskOrders = ref([])
const recentActivity = ref([])
const avgTimeData = ref([])
const riskPage = ref(1)
const activityPage = ref(1)
const riskTotal = ref(0)
const activityTotal = ref(0)
const riskLoading = ref(false)
const activityLoading = ref(false)
const tablePageSize = 10
const riskPagination = computed(() => ({ page: riskPage.value, pageSize: tablePageSize, itemCount: riskTotal.value, showSizePicker: false }))
const activityPagination = computed(() => ({ page: activityPage.value, pageSize: tablePageSize, itemCount: activityTotal.value, showSizePicker: false }))

const statusRef = ref(null)
const backlogRef = ref(null)
const trendRef = ref(null)
let statusChart = null
let backlogChart = null
let trendChart = null
let pollTimer = null

const statusText = { pending: '待审批', approved: '审批中', rejected: '已驳回', completed: '已完成' }
const riskText = { overdue: '已超期', due_soon: '临近交付' }
const riskType = { overdue: 'error', due_soon: 'warning' }

const riskColumns = [
  { title: '询案号', key: 'inquiry_no', width: 130, render: row => row.inquiry_no || '暂无询案号' },
  { title: '客户', key: 'customer_name', ellipsis: { tooltip: true } },
  { title: '当前节点', key: 'node_label', width: 110 },
  { title: '交付日期', key: 'delivery_date', width: 120, render: row => formatDateTime(row.delivery_date) },
  { title: '风险', key: 'risk_type', width: 90, render: row => h(NTag, { size: 'small', type: riskType[row.risk_type] || 'warning' }, { default: () => riskText[row.risk_type] || row.risk_type }) },
]

const activityColumns = [
  { title: '询案号', key: 'inquiry_no', width: 130, render: row => row.inquiry_no || '暂无询案号' },
  { title: '动态', key: 'event_label', ellipsis: { tooltip: true } },
  { title: '操作人', key: 'operator_name', width: 90, render: row => row.operator_name || '-' },
  { title: '时间', key: 'created_at', width: 120, render: row => formatDateTime(row.created_at) },
]

function handleCardClick(filterKey) {
  router.push({ path: '/orders', query: { filter_type: filterKey } })
}

function setOverview(data) {
  summary.value = { ...summary.value, ...(data.summary || {}) }
  statusData.value = data.status_distribution || []
  nodeData.value = data.node_backlog || []
  trendData.value = data.order_trend || []
  riskOrders.value = data.risk_orders || []
  recentActivity.value = data.recent_activity || []
  riskTotal.value = riskOrders.value.length
  activityTotal.value = data.recent_activity_total ?? recentActivity.value.length
  avgTimeData.value = data.avg_node_time || []
}

async function loadRiskPage() {
  riskLoading.value = true
  try {
    const response = await getRiskOrders({ page: riskPage.value, page_size: tablePageSize })
    riskOrders.value = response.data.items || []
    riskTotal.value = response.data.total || 0
  } catch {
    // Older backend responses remain usable through the overview fallback.
  } finally {
    riskLoading.value = false
  }
}

async function loadActivityPage() {
  activityLoading.value = true
  try {
    const response = await getRecentActivity({ page: activityPage.value, page_size: tablePageSize })
    recentActivity.value = response.data.items || []
    activityTotal.value = response.data.total || 0
  } catch {
    // Older backend responses remain usable through the overview fallback.
  } finally {
    activityLoading.value = false
  }
}

async function handleRiskPage(page) {
  riskPage.value = page
  await loadRiskPage()
}

async function handleActivityPage(page) {
  activityPage.value = page
  await loadActivityPage()
}

async function loadAll() {
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await getOverview()
    setOverview(response.data)
    await Promise.all([loadRiskPage(), loadActivityPage()])
  } catch {
    try {
      const [summaryResponse, nodeResponse, avgResponse] = await Promise.all([
        getSummary(), getNodeDistribution(), getAvgTime(),
      ])
      summary.value = { ...summary.value, ...summaryResponse.data }
      nodeData.value = nodeResponse.data
      avgTimeData.value = avgResponse.data
      await Promise.all([loadRiskPage(), loadActivityPage()])
    } catch (error) {
      errorMessage.value = error.response?.data?.detail || '数据全览加载失败，请稍后重试'
    }
  } finally {
    loading.value = false
    updateCharts()
  }
}

function updateCharts() {
  if (statusChart) {
    statusChart.setOption({
      color: ['#2563eb', '#159a68', '#d97706', '#dc4b4b'],
      tooltip: { trigger: 'item' },
      legend: { bottom: 0, left: 'center', textStyle: { color: '#6b7280' } },
      series: [{
        type: 'pie',
        radius: ['46%', '70%'],
        center: ['50%', '43%'],
        label: { formatter: '{b} {c}', color: '#374151' },
        data: statusData.value.map(item => ({ name: item.label || statusText[item.status], value: item.count })),
      }],
    }, { notMerge: true })
  }
  if (backlogChart) {
    const data = [...nodeData.value].sort((a, b) => b.count - a.count)
    backlogChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { top: 8, right: 18, bottom: 8, left: 82 },
      xAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#eef1f4' } } },
      yAxis: { type: 'category', inverse: true, data: data.map(item => item.node_label) },
      series: [{
        type: 'bar',
        data: data.map(item => item.count),
        barWidth: 14,
        itemStyle: { color: '#2563eb', borderRadius: [0, 4, 4, 0] },
      }],
    }, { notMerge: true })
  }
  if (trendChart) {
    trendChart.setOption({
      tooltip: { trigger: 'axis' },
      legend: { top: 0, right: 0, textStyle: { color: '#6b7280' } },
      grid: { top: 34, right: 12, bottom: 26, left: 34 },
      xAxis: { type: 'category', data: trendData.value.map(item => item.date.slice(5)), axisLabel: { color: '#9ca3af', interval: 6 } },
      yAxis: { type: 'value', minInterval: 1, splitLine: { lineStyle: { color: '#eef1f4' } } },
      series: [
        { name: '新增', type: 'line', smooth: true, showSymbol: false, data: trendData.value.map(item => item.new_count), lineStyle: { color: '#2563eb', width: 2 } },
        { name: '完成', type: 'line', smooth: true, showSymbol: false, data: trendData.value.map(item => item.completed_count), lineStyle: { color: '#159a68', width: 2 } },
      ],
    }, { notMerge: true })
  }
}

function avgWidth(value) {
  const max = Math.max(...avgTimeData.value.map(item => Number(item.avg_hours || 0)), 24)
  return Math.min(100, Math.max(4, Number(value || 0) / max * 100)) + '%'
}

useSSE(ssePath(), {
  onMessage(data) {
    if (data && data.today_new !== undefined) {
      summary.value = { ...summary.value, ...data }
    }
  },
})

onMounted(async () => {
  await nextTick()
  if (statusRef.value) statusChart = echarts.init(statusRef.value)
  if (backlogRef.value) backlogChart = echarts.init(backlogRef.value)
  if (trendRef.value) trendChart = echarts.init(trendRef.value)
  await loadAll()
  pollTimer = setInterval(loadAll, 30000)
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
  window.removeEventListener('resize', handleResize)
  statusChart?.dispose()
  backlogChart?.dispose()
  trendChart?.dispose()
})

function handleResize() {
  statusChart?.resize()
  backlogChart?.resize()
  trendChart?.resize()
}
</script>

<style scoped>
.dashboard-page { width: 100%; }
.dashboard-heading { display: flex; align-items: end; justify-content: space-between; gap: 16px; }
.dashboard-heading h1 { margin: 0 0 5px; font-size: 22px; font-weight: 750; letter-spacing: 0; }
.dashboard-heading .n-text { font-size: 13px; }
.dashboard-panel { border-radius: 6px; }
.activity-retention { display: block; margin-top: 8px; font-size: 12px; }
.chart-box { width: 100%; height: 250px; }
.chart-box--compact { height: 250px; }
.avg-time-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px 28px; }
.avg-time-row { display: grid; grid-template-columns: 76px 1fr 72px; gap: 9px; align-items: center; font-size: 12px; }
.avg-time-label { overflow: hidden; white-space: nowrap; text-overflow: ellipsis; color: #4b5563; }
.avg-time-track { height: 9px; overflow: hidden; border-radius: 3px; background: #eef2f7; }
.avg-time-fill { display: block; height: 100%; border-radius: 3px; background: #2563eb; }
.avg-time-fill.warning { background: #d97706; }
.avg-time-row strong { text-align: right; font-size: 11px; color: #4b5563; }
@media (max-width: 900px) { .avg-time-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) {
  .dashboard-heading { align-items: flex-start; flex-direction: column; }
  .avg-time-grid { grid-template-columns: 1fr; }
}
</style>

<template>
  <main class="dashboard-page">
    <header class="dashboard-heading">
      <div>
        <h1>订单流转总览</h1>
        <p>聚焦订单所在阶段、当前待办、ERP 同步与异常分支。</p>
      </div>
      <n-button type="primary" :loading="loading" @click="goOrders()">查看订单列表
      </n-button>
    </header>

    <n-alert v-if="errorMessage" class="dashboard-alert" type="error" :show-icon="true">
      {{ errorMessage }}
    </n-alert>

    <section class="summary-grid" aria-label="订单数据汇总">
      <button
        v-for="card in summaryCards"
        :key="card.key"
        type="button"
        :class="['summary-card', { 'personal-task-card': card.key === 'personal_tasks' }]"
        @click="handleCardClick(card.filterKey)"
      >
        <span class="summary-label">{{ card.label }}</span>
        <strong class="summary-value">{{ card.value }}</strong>
        <small :class="['summary-helper', card.tone]">{{ card.helper }}</small>
      </button>
    </section>

    <section class="dashboard-grid">
      <section class="dashboard-card phase-card">
        <div class="card-heading">
          <h2>各阶段订单分布</h2>
          <button type="button" class="text-link" @click="goOrders()">查看明细</button>
        </div>
        <button
          v-for="phase in phaseRows"
          :key="phase.node"
          type="button"
          class="phase-row"
          @click="goOrders({ node: phase.node })"
        >
          <span class="phase-label">{{ phase.label }}</span>
          <span class="phase-track"><i :class="phase.tone" :style="{ width: phase.width }"></i></span>
          <strong class="phase-count">{{ phase.count }} 单</strong>
        </button>
        <n-empty v-if="!phaseRows.length" description="暂无阶段数据" />
      </section>

      <section class="dashboard-card activity-card">
        <div class="card-heading">
          <h2>最近动态</h2>
          <button type="button" class="text-link" @click="goOrders()">查看订单</button>
        </div>
        <button
          v-for="item in activityRows"
          :key="item.id"
          type="button"
          class="activity-row"
          @click="goOrder(item.order_id)"
        >
          <span :class="['activity-dot', item.tone]"></span>
          <span class="activity-copy">
            <strong>{{ item.title }}</strong>
            <small>{{ item.description }}</small>
          </span>
          <time>{{ item.relativeTime }}</time>
        </button>
        <n-empty v-if="!activityRows.length" description="暂无最近动态" />
      </section>
    </section>
  </main>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NButton, NEmpty } from 'naive-ui'
import { getOverview, getNodeDistribution, getSummary, ssePath } from '../api/dashboard'
import { getPersonalTasks } from '../api/tasks'
import { useSSE } from '../hooks/useSSE'
import { orderDetailLocation } from '../utils/order-navigation'

const router = useRouter()
const loading = ref(false)
const errorMessage = ref('')
const summary = ref({
  in_progress: 0,
  pending_tasks: 0,
  paused_orders: 0,
  erp_sync_abnormal: 0,
  today_completed: 0,
})
const nodeData = ref([])
const recentActivity = ref([])
const personalTaskSummary = ref({ total: 0, pending: 0, today: 0, completed: 0 })
let pollTimer = null

const phaseDefinitions = [
  { node: 1, label: '寻案阶段', tone: 'green' },
  { node: 2, label: '立项开发阶段', tone: 'blue' },
  { node: 3, label: 'PMC 阶段', tone: 'purple' },
  { node: 4, label: '生产阶段', tone: 'orange' },
  { node: 5, label: '出货阶段', tone: 'red' },
]

const summaryCards = computed(() => [
  { key: 'personal_tasks', label: '我的待办', value: personalTaskSummary.value.pending || 0, helper: '系统任务 + 个人事项', tone: 'blue', filterKey: 'personal_tasks' },
  { key: 'in_progress', label: '进行中订单', value: summary.value.in_progress || 0, helper: '当前运行中', tone: 'green', filterKey: 'in_progress' },
  { key: 'pending_tasks', label: '当前待处理', value: summary.value.pending_tasks || 0, helper: '等待节点处理', tone: 'blue', filterKey: 'pending_tasks' },
  { key: 'pmc', label: 'PMC 阶段', value: countForNode(3), helper: '按阶段汇总', tone: 'purple', filterKey: 'node:3' },
  { key: 'paused_orders', label: '已暂停订单', value: summary.value.paused_orders || 0, helper: '等待恢复处理', tone: 'orange', filterKey: 'paused' },
  { key: 'erp_sync_abnormal', label: 'ERP 同步异常', value: summary.value.erp_sync_abnormal || 0, helper: '来自已接入 ERP 的实际同步结果', tone: 'red', filterKey: 'abnormal' },
  { key: 'today_completed', label: '今日已结案', value: summary.value.today_completed || 0, helper: '结案完成后自动归档', tone: 'green', filterKey: 'today_completed' },
])

const phaseRows = computed(() => {
  const counts = phaseDefinitions.map(phase => countForNode(phase.node))
  const max = Math.max(...counts, 1)
  return phaseDefinitions.map((phase, index) => ({
    ...phase,
    count: counts[index],
    width: counts[index] ? `${Math.max(8, counts[index] / max * 100)}%` : '0%',
  }))
})

const activityRows = computed(() => recentActivity.value.slice(0, 4).map(item => ({
  ...item,
  title: `${item.inquiry_no || '订单'} ${normalizeActivityLabel(item.event_label)}`,
  description: item.operator_name ? `${item.operator_name} 已完成节点处理` : '订单状态已更新',
  relativeTime: relativeTime(item.created_at),
  tone: activityTone(item),
})))

function normalizeActivityLabel(label) {
  return String(label || '状态更新')
}

function countForNode(nodeId) {
  const item = nodeData.value.find(entry => Number(entry.node_id) === nodeId)
  return Number(item?.count || 0)
}

function activityTone(item) {
  const text = `${item.event_label || ''} ${item.node_label || ''}`
  if (text.includes('驳回') || text.includes('异常')) return 'red'
  if (text.includes('暂停') || text.includes('风险')) return 'orange'
  if (text.includes('完成') || text.includes('结案')) return 'green'
  return 'blue'
}

function relativeTime(value) {
  if (!value) return '刚刚'
  const time = new Date(value).getTime()
  if (!Number.isFinite(time)) return '刚刚'
  const minutes = Math.max(0, Math.floor((Date.now() - time) / 60000))
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes} 分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} 小时前`
  return `${Math.floor(hours / 24)} 天前`
}

function goOrders(query = {}) {
  const normalized = { ...query }
  if (typeof normalized.node === 'number') normalized.node = String(normalized.node)
  if (typeof normalized.filter_type === 'string') router.push({ path: '/orders', query: normalized })
  else router.push({ path: '/orders', query: normalized })
}

function handleCardClick(filterKey) {
  if (filterKey === 'personal_tasks') {
    router.push('/my-tasks')
    return
  }
  if (filterKey.startsWith('node:')) {
    goOrders({ node: filterKey.slice(5) })
    return
  }
  goOrders({ filter_type: filterKey })
}

function goOrder(orderId) {
  if (orderId) router.push(orderDetailLocation(orderId, '/orders'))
}

function setOverview(data) {
  summary.value = { ...summary.value, ...(data.summary || {}) }
  nodeData.value = data.node_backlog || []
  recentActivity.value = data.recent_activity || []
}

async function loadAll() {
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await getOverview()
    setOverview(response.data)
  } catch {
    try {
      const [summaryResponse, nodeResponse] = await Promise.all([getSummary(), getNodeDistribution()])
      summary.value = { ...summary.value, ...summaryResponse.data }
      nodeData.value = nodeResponse.data || []
    } catch (error) {
      errorMessage.value = error.response?.data?.detail || '数据全览加载失败，请稍后重试'
    }
  } finally {
    loading.value = false
  }
}

async function loadPersonalTaskSummary() {
  try {
    const response = await getPersonalTasks()
    personalTaskSummary.value = { ...personalTaskSummary.value, ...(response.data?.summary || {}) }
  } catch {
    // The dashboard remains usable when the personal task endpoint is unavailable.
  }
}

useSSE(ssePath(), {
  onMessage(data) {
    if (data && data.in_progress !== undefined) summary.value = { ...summary.value, ...data }
  },
})

onMounted(async () => {
  await Promise.all([loadAll(), loadPersonalTaskSummary()])
  pollTimer = setInterval(() => {
    loadAll()
    loadPersonalTaskSummary()
  }, 30000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>

<style scoped>
.dashboard-page { width: 100%; max-width: none; margin: 0; }
.dashboard-heading { display: flex; align-items: end; justify-content: space-between; gap: 16px; margin: 16px 0 20px; }
.dashboard-heading h1 { margin: 0; color: #18263a; font-size: 25px; font-weight: 780; }
.dashboard-heading p { margin: 6px 0 0; color: #71819a; font-size: 13px; }
.dashboard-alert { margin-bottom: 16px; }
.summary-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 14px; }
.summary-card { min-height: 128px; padding: 19px 16px 15px; border: 1px solid #e5ebf2; border-radius: 10px; background: #fff; color: #1e2b3d; text-align: left; cursor: pointer; box-shadow: 0 8px 22px rgba(21, 42, 70, .045); transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease; }
.summary-card:hover { border-color: #a7c9ef; box-shadow: 0 12px 24px rgba(21, 42, 70, .1); transform: translateY(-2px); }
.personal-task-card { border-color: #b7d1fb; background: linear-gradient(145deg, #fff, #f6f9ff); }
.summary-label { display: block; color: #71819a; font-size: 12px; }
.summary-value { display: block; margin: 13px 0 10px; font-size: 30px; line-height: 1; }
.summary-helper { font-size: 12px; }
.summary-helper.green { color: #159a68; }.summary-helper.blue { color: #2563eb; }.summary-helper.purple { color: #7c3aed; }.summary-helper.orange { color: #d97706; }.summary-helper.red { color: #dc4b4b; }
.dashboard-grid { display: grid; grid-template-columns: 1.35fr .95fr; gap: 16px; margin-top: 16px; }
.dashboard-card { min-width: 0; padding: 20px; border: 1px solid #e5ebf2; border-radius: 10px; background: #fff; box-shadow: 0 8px 22px rgba(21, 42, 70, .045); }
.card-heading { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 18px; }
.card-heading h2 { margin: 0; color: #1b2b42; font-size: 17px; }
.text-link { padding: 0; border: 0; background: transparent; color: #2563eb; font-size: 13px; cursor: pointer; }
.text-link:hover { color: #174bb3; text-decoration: underline; }
.phase-row { display: grid; grid-template-columns: 112px minmax(80px, 1fr) 48px; align-items: center; gap: 12px; width: 100%; min-height: 36px; padding: 0; border: 0; background: transparent; color: #26374d; text-align: left; cursor: pointer; }
.phase-row:hover .phase-label { color: #176bd0; }.phase-label { font-size: 13px; }.phase-track { height: 9px; overflow: hidden; border-radius: 9px; background: #edf1f5; }.phase-track i { display: block; height: 100%; border-radius: inherit; }.phase-track i.green { background: #159a68; }.phase-track i.blue { background: #2563eb; }.phase-track i.purple { background: #7c3aed; }.phase-track i.orange { background: #d97706; }.phase-track i.red { background: #dc4b4b; }.phase-count { color: #71819a; font-size: 12px; font-weight: 500; text-align: right; }
.activity-row { display: grid; grid-template-columns: 10px minmax(0, 1fr) auto; align-items: start; gap: 10px; width: 100%; min-height: 52px; padding: 2px 0; border: 0; background: transparent; color: #20334d; text-align: left; cursor: pointer; }.activity-row:hover .activity-copy strong { color: #176bd0; }.activity-dot { width: 9px; height: 9px; margin-top: 5px; border-radius: 50%; }.activity-dot.green { background: #159a68; }.activity-dot.blue { background: #2563eb; }.activity-dot.orange { background: #d97706; }.activity-dot.red { background: #dc4b4b; }.activity-copy { min-width: 0; }.activity-copy strong,.activity-copy small { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }.activity-copy strong { font-size: 13px; }.activity-copy small { margin-top: 4px; color: #71819a; font-size: 12px; }.activity-row time { color: #71819a; font-size: 12px; white-space: nowrap; }
@media (max-width: 1050px) { .summary-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 760px) { .dashboard-grid { grid-template-columns: 1fr; }.dashboard-heading { align-items: flex-start; flex-direction: column; }.summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 460px) { .summary-grid { grid-template-columns: 1fr; }.phase-row { grid-template-columns: 105px minmax(50px, 1fr) 42px; gap: 7px; } }
</style>

<template>
  <main class="dashboard-page">
    <PageScrollFrame>
    <template #fixed>
    <PageContext class="compact-page-context">

    <header class="dashboard-heading">
      <div>
        <h1>订单流转总览</h1>
        <p>聚焦订单所在阶段、当前待办、ERP 同步与异常分支。</p>
      </div>
    </header>
    </PageContext>
    </template>

    <n-alert v-if="errorMessage" class="dashboard-alert" type="error" :show-icon="true">
      {{ errorMessage }}
    </n-alert>

    <section class="summary-grid" aria-label="订单数据汇总">
      <button
        v-for="card in summaryCards"
        :key="card.key"
        type="button"
        class="summary-card"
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
          <button type="button" class="text-link" @click="showTransitionHistory = true">查看操作汇总</button>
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
    <TransitionHistoryModal v-model:show="showTransitionHistory" />
  </PageScrollFrame>
  </main>
</template>

<script setup>
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NEmpty } from 'naive-ui'
import { getOverview, getNodeDistribution, getRecentActivity, getSummary, ssePath } from '../api/dashboard'
import { useSSE } from '../hooks/useSSE'
import { orderDetailLocation } from '../utils/order-navigation'
import TransitionHistoryModal from '../components/TransitionHistoryModal.vue'

const router = useRouter()
const loading = ref(false)
const errorMessage = ref('')
const summary = ref({
  total_orders: 0,
  in_progress: 0,
  month_new: 0,
  month_completed: 0,
  delivery_risk: 0,
  stage_overdue: 0,
})
const nodeData = ref([])
const recentActivity = ref([])
const showTransitionHistory = ref(false)
let pollTimer = null

const phaseDefinitions = [
  { node: 1, label: '寻案阶段', tone: 'green' },
  { node: 2, label: '立项开发阶段', tone: 'blue' },
  { node: 3, label: 'PMC 阶段', tone: 'purple' },
  { node: 4, label: '生产阶段', tone: 'orange' },
  { node: 5, label: '出货阶段', tone: 'red' },
]

const summaryCards = computed(() => [
  { key: 'total_orders', label: '订单总量', value: summary.value.total_orders || 0, helper: '当前全部订单', tone: 'blue', filterKey: '' },
  { key: 'in_progress', label: '在制订单', value: summary.value.in_progress || 0, helper: '尚未结案的订单', tone: 'green', filterKey: 'in_progress' },
  { key: 'month_new', label: '本月新增', value: summary.value.month_new || 0, helper: '本月新建订单', tone: 'blue', filterKey: 'month_new' },
  { key: 'month_completed', label: '本月结案', value: summary.value.month_completed || 0, helper: '本月完成归档', tone: 'green', filterKey: 'month_completed' },
  { key: 'delivery_risk', label: '交期风险', value: summary.value.delivery_risk || 0, helper: '已逾期或 7 日内到期', tone: 'orange', filterKey: 'delivery_risk' },
  { key: 'stage_overdue', label: '节点超时', value: summary.value.stage_overdue || 0, helper: '超过当前节点时限', tone: 'red', filterKey: 'stage_overdue' },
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

async function refreshRecentActivity() {
  try {
    const response = await getRecentActivity({ page: 1, page_size: 10 })
    recentActivity.value = response.data?.items || []
  } catch {
    // The summary dashboard remains usable when the lightweight activity refresh fails.
  }
}
function goOrders(query = {}) {
  const normalized = { ...query }
  if (typeof normalized.node === 'number') normalized.node = String(normalized.node)
  if (typeof normalized.filter_type === 'string') router.push({ path: '/orders', query: normalized })
  else router.push({ path: '/orders', query: normalized })
}

function handleCardClick(filterKey) {
  if (!filterKey) {
    goOrders()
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

useSSE(ssePath(), {
  onMessage(data) {
    if (data && data.in_progress !== undefined) summary.value = { ...summary.value, ...data }
    refreshRecentActivity()
  },
})

onMounted(async () => {
  await loadAll()
  pollTimer = setInterval(() => {
    loadAll()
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
.summary-card { min-height: 128px; padding: 19px 16px 15px; border: 1px solid #e5ebf2; border-radius: 10px; background: #fff; color: #1e2b3d; text-align: left; cursor: pointer;  transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease; }
.summary-card:hover { border-color: #a7c9ef;  transform: translateY(-2px); }
.summary-label { display: block; color: #71819a; font-size: 12px; }
.summary-value { display: block; margin: 13px 0 10px; font-size: 30px; line-height: 1; }
.summary-helper { font-size: 12px; }
.summary-helper.green { color: #159a68; }.summary-helper.blue { color: #2563eb; }.summary-helper.purple { color: #7c3aed; }.summary-helper.orange { color: #d97706; }.summary-helper.red { color: #dc4b4b; }
.dashboard-grid { display: grid; grid-template-columns: 1.35fr .95fr; gap: 16px; margin-top: 16px; }
.dashboard-card { min-width: 0; padding: 20px; border: 1px solid #e5ebf2; border-radius: 10px; background: #fff;  }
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

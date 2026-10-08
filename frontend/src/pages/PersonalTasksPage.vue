<template>
  <main class="personal-tasks-page">
    <PageScrollFrame>
    <template #fixed>
    <PageContext class="compact-page-context personal-tasks-context">
    <header class="page-heading">
      <div>
        <h1>个人待办</h1>
        <p>集中查看当前需要你处理的系统任务和个人手工事项</p>
      </div>
      <n-button type="primary" @click="openCreate">＋ 新建个人事项</n-button>
    </header>

    <section class="summary-grid" aria-label="代办统计">
      <article v-for="item in summaryCards" :key="item.key" class="summary-card">
        <span class="summary-label">{{ item.label }}</span>
        <strong>{{ item.value }}</strong>
        <small>{{ item.hint }}</small>
      </article>
    </section>

    <section class="tasks-panel">
      <div class="task-toolbar">
        <n-input v-model:value="searchQuery" clearable placeholder="搜索任务、订单号或客户名称" class="task-search" />
        <n-select v-model:value="typeFilter" :options="typeOptions" class="task-filter" />
        <n-select v-model:value="priorityFilter" :options="priorityOptions" class="task-filter" />
        <n-select v-model:value="statusFilter" :options="statusOptions" class="task-filter" />
      </div>

      <nav class="task-tabs" aria-label="任务状态筛选" role="tablist">
        <button v-for="tab in tabs" :key="tab.key" type="button" :class="{ active: activeTab === tab.key }" role="tab" :aria-selected="activeTab === tab.key" @click="activeTab = tab.key">
          {{ tab.label }} <span>{{ tab.count }}</span>
        </button>
      </nav>
    </section>
    </PageContext>
    </template>

    <section class="tasks-panel task-list-panel">
      <div class="task-section-title">
        <h2>需要优先处理</h2>
        <span>按截止时间排序</span>
      </div>

      <n-alert v-if="errorMessage" type="error" :show-icon="true" class="state-message">
        {{ errorMessage }}
        <template #action><n-button text type="error" @click="fetchTasks">重新加载</n-button></template>
      </n-alert>

      <n-spin :show="loading">
        <div v-if="empty" class="empty-state">
          <div class="empty-icon">✓</div>
          <h3>暂无符合条件的代办</h3>
          <p>可以调整筛选条件，或新建一个个人事项。</p>
          <n-button secondary @click="openCreate">新建个人事项</n-button>
        </div>

        <div v-else class="task-list">
          <article v-for="task in filteredTasks" :key="`${task.task_type}-${task.id}`" class="task-card">
            <div class="task-main">
              <div class="task-title-line">
                <h3>{{ task.title }}</h3>
                <span class="task-tag" :class="task.task_type === 'system' ? 'system' : 'manual'">{{ task.task_type === 'system' ? '系统任务' : '个人事项' }}</span>
                <span v-if="task.priority === 'high'" class="task-tag high">高优先级</span>
                <span v-if="task.status === 'completed'" class="task-tag done">已完成</span>
              </div>

              <div v-if="task.task_type === 'system'" class="task-order-meta">
                <span>询案号：{{ task.inquiry_no || '待补充' }}</span>
                <span>立项号：{{ task.project_no || '待补充' }}</span>
                <span>客户：{{ task.customer_name || '—' }}</span>
              </div>
              <p v-else class="task-meta">{{ task.note || '个人手工事项' }}<span v-if="task.customer_name"> · 关联客户：{{ task.customer_name }}</span></p>

              <div class="task-status">
                <span>应完成时间：{{ formatDueAt(task.due_at, task.task_type === 'system' ? '待配置' : '待安排') }}</span>
                <span class="task-due" :class="{ overdue: dueInfo(task).overdue, completed: task.status === 'completed' }">{{ formatDueStatus(task) }}</span>
              </div>
            </div>

            <div class="task-actions">
              <n-button v-if="task.task_type === 'system'" size="small" type="primary" @click="openOrder(task.order_id)">进入订单</n-button>
              <template v-else>
                <n-button v-if="task.status !== 'completed'" size="small" @click="openEdit(task)">编辑</n-button>
                <n-button v-if="task.status !== 'completed'" size="small" type="success" secondary @click="handleComplete(task)">完成</n-button>
                <n-button size="small" type="error" secondary @click="handleDelete(task)">删除</n-button>
              </template>
            </div>
          </article>
        </div>
      </n-spin>
    </section>

    <n-modal v-model:show="showModal" preset="card" :title="editingTask ? '编辑个人事项' : '新建个人事项'" class="task-modal" style="width: 520px">
      <n-form ref="formRef" :model="form" :rules="rules" label-placement="top">
        <n-form-item label="事项标题" path="title"><n-input v-model:value="form.title" placeholder="请输入事项标题" maxlength="100" show-count /></n-form-item>
        <n-form-item label="备注"><n-input v-model:value="form.note" type="textarea" placeholder="补充说明（可选）" :autosize="{ minRows: 3, maxRows: 5 }" maxlength="500" /></n-form-item>
        <div class="form-row">
          <n-form-item label="截止时间"><n-date-picker v-model:value="form.dueAt" type="datetime" clearable /></n-form-item>
          <n-form-item label="优先级"><n-select v-model:value="form.priority" :options="priorityFormOptions" /></n-form-item>
        </div>
        <div class="modal-actions"><n-button @click="showModal = false">取消</n-button><n-button type="primary" :loading="saving" @click="saveTask">保存</n-button></div>
      </n-form>
    </n-modal>
  </PageScrollFrame>
  </main>
</template>

<script setup>
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NButton, NDatePicker, NForm, NFormItem, NInput, NModal, NSelect, NSpin, useDialog, useMessage } from 'naive-ui'
import { completeManualTask, createManualTask, deleteManualTask, getPersonalTasks, updateManualTask } from '../api/tasks'
import { orderDetailLocation } from '../utils/order-navigation'
import { parseDateTime } from '../utils/time'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const formRef = ref(null)
const loading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const tasks = ref([])
const summary = ref({ total: 0, pending: 0, today: 0, completed: 0, overdue: 0, week_completed: 0 })
const activeTab = ref('all')
const searchQuery = ref('')
const typeFilter = ref('all')
const priorityFilter = ref('all')
const statusFilter = ref('all')
const showModal = ref(false)
const editingTask = ref(null)
const form = ref({ title: '', note: '', dueAt: null, priority: 'normal' })

const typeOptions = [{ label: '全部类型', value: 'all' }, { label: '系统任务', value: 'system' }, { label: '个人事项', value: 'manual' }]
const priorityOptions = [{ label: '全部优先级', value: 'all' }, { label: '高优先级', value: 'high' }, { label: '普通', value: 'normal' }]
const priorityFormOptions = [{ label: '普通', value: 'normal' }, { label: '高优先级', value: 'high' }]
const statusOptions = [{ label: '全部状态', value: 'all' }, { label: '待处理', value: 'pending' }, { label: '已完成', value: 'completed' }]
const rules = { title: { required: true, message: '请输入事项标题', trigger: ['input', 'blur'] } }

const summaryCards = computed(() => [
  { key: 'pending', label: '待处理', value: summary.value.pending, hint: '等待你处理' },
  { key: 'overdue', label: '已逾期', value: overdueCount.value, hint: '需要优先处理' },
  { key: 'today', label: '今日到期', value: summary.value.today, hint: '今天需要完成' },
  { key: 'week_completed', label: '本周已完成', value: summary.value.week_completed || summary.value.completed, hint: '持续保持推进' },
])
const tabs = computed(() => [
  { key: 'all', label: '全部', count: tasks.value.length },
  { key: 'pending', label: '待处理', count: tasks.value.filter((task) => task.status !== 'completed').length },
  { key: 'today', label: '今日到期', count: tasks.value.filter((task) => isDueToday(task) && task.status !== 'completed').length },
  { key: 'completed', label: '已完成', count: tasks.value.filter((task) => task.status === 'completed').length },
])
const overdueCount = computed(() => summary.value.overdue || tasks.value.filter((task) => dueInfo(task).overdue).length)
const filteredTasks = computed(() => tasks.value.filter((task) => {
  const search = searchQuery.value.trim().toLowerCase()
  const text = [task.title, task.note, task.inquiry_no, task.project_no, task.customer_name, task.stage_name].filter(Boolean).join(' ').toLowerCase()
  const tabMatch = activeTab.value === 'all' || (activeTab.value === 'completed' ? task.status === 'completed' : activeTab.value === 'today' ? isDueToday(task) && task.status !== 'completed' : task.status !== 'completed')
  const typeMatch = typeFilter.value === 'all' || task.task_type === typeFilter.value
  const priorityMatch = priorityFilter.value === 'all' || task.priority === priorityFilter.value
  const statusMatch = statusFilter.value === 'all' || task.status === statusFilter.value
  return tabMatch && typeMatch && priorityMatch && statusMatch && (!search || text.includes(search))
}).sort((left, right) => {
  if (left.status !== right.status) return left.status === 'completed' ? 1 : -1
  const leftTime = parseDateTime(left.due_at)?.getTime() ?? Number.MAX_SAFE_INTEGER
  const rightTime = parseDateTime(right.due_at)?.getTime() ?? Number.MAX_SAFE_INTEGER
  return leftTime - rightTime
}))
const empty = computed(() => !loading.value && !errorMessage.value && filteredTasks.value.length === 0)

function dateKey(value) {
  const date = parseDateTime(value)
  if (!date) return ''
  return `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`
}
function isDueToday(task) { return Boolean(task.due_at) && dateKey(task.due_at) === dateKey(new Date()) }
function dueInfo(task) {
  if (task.status === 'completed') return { label: '已完成', overdue: false }
  if (!task.due_at) return { label: task.task_type === 'system' ? '待配置截止时间' : '待安排', overdue: false }
  const due = parseDateTime(task.due_at)
  if (!due) return { label: '待配置截止时间', overdue: false }
  const diff = Date.now() - due.getTime()
  return { label: diff > 0 ? `已逾期${formatDuration(diff)}` : `距离逾期还有${formatDuration(-diff)}`, overdue: diff > 0 }
}
function formatDuration(milliseconds) {
  const totalMinutes = Math.max(1, Math.floor(milliseconds / 60000))
  const days = Math.floor(totalMinutes / 1440)
  const hours = Math.floor((totalMinutes % 1440) / 60)
  const minutes = totalMinutes % 60
  if (days) return `${days}天${hours}小时`
  if (hours) return `${hours}小时${minutes}分钟`
  return `${minutes}分钟`
}
function formatDueAt(value, fallback = '待配置') {
  if (!value) return fallback
  const date = parseDateTime(value)
  if (!date) return fallback
  return date.toLocaleString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false })
}
function formatDueStatus(task) { return dueInfo(task).label }
function resetForm() { form.value = { title: '', note: '', dueAt: null, priority: 'normal' }; editingTask.value = null }
function openCreate() { resetForm(); showModal.value = true }
function openEdit(task) { editingTask.value = task; form.value = { title: task.title || '', note: task.note || '', dueAt: parseDateTime(task.due_at)?.getTime() ?? null, priority: task.priority || 'normal' }; showModal.value = true }
async function saveTask() {
  try {
    await formRef.value?.validate()
    saving.value = true
    const payload = { title: form.value.title.trim(), note: form.value.note?.trim() || null, due_at: form.value.dueAt ? new Date(form.value.dueAt).toISOString() : null, priority: form.value.priority }
    if (editingTask.value) await updateManualTask(editingTask.value.id, payload)
    else await createManualTask(payload)
    showModal.value = false
    message.success(editingTask.value ? '个人事项已更新' : '个人事项已创建')
    await fetchTasks()
  } catch (error) {
    if (error?.response) message.error(error.response?.data?.detail || '保存个人事项失败')
  } finally { saving.value = false }
}
function confirmAction(content, action) { dialog.warning({ title: '请确认', content, positiveText: '确认', negativeText: '取消', onPositiveClick: action }) }
function handleComplete(task) { confirmAction('完成后该事项会移入已完成，是否继续？', async () => { await completeManualTask(task.id); message.success('个人事项已完成'); await fetchTasks() }) }
function handleDelete(task) { confirmAction('删除后无法恢复，是否删除该个人事项？', async () => { await deleteManualTask(task.id); message.success('个人事项已删除'); await fetchTasks() }) }
function openOrder(orderId) { if (orderId) router.push(orderDetailLocation(orderId, '/my-tasks')) }
async function fetchTasks() {
  loading.value = true
  errorMessage.value = ''
  try {
    const response = await getPersonalTasks()
    tasks.value = response.data?.items || []
    summary.value = { ...summary.value, ...(response.data?.summary || {}) }
  } catch (error) {
    tasks.value = []
    errorMessage.value = error.response?.data?.detail || '个人待办加载失败，请稍后重试'
  } finally { loading.value = false }
}
onMounted(fetchTasks)
</script>

<style scoped>
.personal-tasks-page { width: 100%; min-width: 1180px; max-width: none; margin: 0; color: #17253a; }
.page-heading { display: flex; align-items: end; justify-content: space-between; gap: 18px; margin: 4px 0 20px; }
.page-heading h1 { margin: 0; color: #17253a; font-size: 26px; font-weight: 780; }
.page-heading p { margin: 7px 0 0; color: #71819a; font-size: 13px; }
.summary-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 12px; }
.summary-card { min-height: 88px; padding: 12px 16px; border: 1px solid #e5ebf2; border-radius: 10px; background: #fff; color: #1e2b3d;  }
.summary-label { display: block; color: #71819a; font-size: 12px; }
.summary-card strong { display: block; margin: 8px 0 6px; color: #1e2b3d; font-size: 28px; line-height: 1; font-weight: 500; }
.summary-card:nth-child(2) strong { color: #dc4b4b; }.summary-card:nth-child(3) strong { color: #159a68; }
.summary-card small { color: #71819a; font-size: 12px; }
.tasks-panel { overflow: hidden; padding: 20px; border: 1px solid #e2e8f0; border-radius: 14px; background: #fff;  }
.task-toolbar { display: grid; grid-template-columns: minmax(230px, 1.3fr) repeat(3, minmax(150px, 1fr)); gap: 10px; margin-bottom: 16px; }
.task-toolbar :deep(.n-base-selection), .task-search :deep(.n-input) { min-height: 37px; border-color: #dfe6ef; border-radius: 7px; background: #fff; }
.task-tabs { display: flex; gap: 30px; border-bottom: 1px solid #e3eaf2; }
.task-tabs button { position: relative; padding: 12px 14px 13px; border: 0; background: transparent; color: #71819a; font-size: 14px; cursor: pointer; }
.task-tabs button.active { color: #168a65; }.task-tabs button.active::after { position: absolute; right: 0; bottom: -1px; left: 0; height: 2px; background: #168a65; content: ''; }.task-tabs span { margin-left: 4px; }
.task-section-title { display: flex; align-items: center; justify-content: space-between; margin: 20px 0 10px; } .tasks-panel.task-list-panel { padding: 14px 20px 16px; } .task-list-panel .task-section-title { margin: 0 0 8px; }.task-section-title h2 { margin: 0; color: #1b2b42; font-size: 17px; }.task-section-title span { color: #71819a; font-size: 12px; }
.task-list { display: grid; gap: 10px; }.task-card { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 18px; padding: 16px; border: 1px solid #e2e8f0; border-radius: 10px; background: #fff; }.task-card:hover { border-color: #a7c9ef; background: #f7fbff; }
.task-main { min-width: 0; }.task-title-line { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; }.task-title-line h3 { overflow: hidden; max-width: 100%; margin: 0; color: #223047; text-overflow: ellipsis; white-space: nowrap; font-size: 14px; font-weight: 600; }
.task-tag { padding: 3px 6px; border-radius: 4px; font-size: 11px; line-height: 1.1; }.task-tag.system { color: #2666a8; background: #eef4fb; }.task-tag.manual { color: #8356bd; background: #f2eaff; }.task-tag.high { color: #d94a5e; background: #fff0f2; }.task-tag.done { color: #158260; background: #e7f7f0; }
.task-order-meta { display: flex; flex-wrap: wrap; gap: 22px; margin-top: 10px; color: #71819a; font-size: 13px; }.task-meta { margin: 10px 0 0; color: #71819a; font-size: 13px; }
.task-status { display: flex; align-items: center; gap: 12px; margin-top: 12px; padding-top: 10px; border-top: 1px solid #edf1f6; color: #71819a; font-size: 12px; }.task-due { padding: 4px 8px; border-radius: 4px; color: #2666a8; background: #eef4fb; white-space: nowrap; }.task-due.overdue { color: #d94a5e; background: #fff0f2; }.task-due.completed { color: #158260; background: #e7f7f0; }
.task-actions { display: flex; align-items: flex-start; gap: 7px; }.state-message { margin: 14px 0; }.empty-state { padding: 55px 20px; color: #71819a; text-align: center; }.empty-state h3 { margin: 12px 0 5px; color: #36455b; }.empty-state p { margin: 0 0 18px; font-size: 13px; }.empty-icon { display: inline-flex; width: 42px; height: 42px; align-items: center; justify-content: center; border-radius: 50%; color: #168a65; background: #e7f6ef; font-size: 20px; }
.task-modal { width: 520px; max-width: calc(100vw - 32px); }.form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }.modal-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 8px; }
@media (max-width: 1050px) { .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }.task-toolbar { grid-template-columns: repeat(2, minmax(150px, 1fr)); }.task-search { grid-column: 1 / -1; } }
@media (max-width: 680px) { .page-heading { align-items: flex-start; flex-direction: column; }.task-toolbar { grid-template-columns: 1fr; }.task-search { grid-column: auto; }.task-tabs { gap: 8px; overflow-x: auto; }.task-card { grid-template-columns: 1fr; }.task-actions { justify-content: flex-start; }.task-order-meta { gap: 8px 18px; }.form-row { grid-template-columns: 1fr; } }
</style>

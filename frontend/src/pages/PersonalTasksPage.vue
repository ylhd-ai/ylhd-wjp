<template>
  <main class="personal-tasks-page">
    <header class="page-heading">
      <div><h1>个人代办</h1><p>集中查看当前需要你处理的系统任务和个人手工事项。</p></div>
      <n-button type="primary" @click="openCreate">＋ 新建个人事项</n-button>
    </header>

    <section class="summary-grid" aria-label="代办统计">
      <button v-for="item in summaryCards" :key="item.key" class="summary-card" :class="{ active: activeTab === item.key }" type="button" @click="activeTab = item.key">
        <span class="summary-label">{{ item.label }}</span><strong>{{ item.value }}</strong><span class="summary-hint">{{ item.hint }}</span>
      </button>
    </section>

    <n-card class="tasks-card" :bordered="false">
      <div class="toolbar"><div><h2>我的任务</h2><p>系统任务由订单流程产生，个人事项仅对自己可见。</p></div><n-select v-model:value="typeFilter" :options="typeOptions" class="type-filter" /></div>
      <n-spin :show="loading">
        <n-alert v-if="errorMessage" type="error" :show-icon="true" class="state-message">
          {{ errorMessage }}<template #action><n-button text type="error" @click="fetchTasks">重新加载</n-button></template>
        </n-alert>
        <div v-else-if="empty" class="empty-state"><div class="empty-icon">✓</div><h3>暂无待办事项</h3><p>当前筛选范围内没有任务，可以新建一个个人事项。</p><n-button secondary @click="openCreate">新建个人事项</n-button></div>
        <div v-else class="task-list">
          <article v-for="task in visibleTasks" :key="`${task.task_type}-${task.id}`" class="task-row">
            <div class="task-type" :class="task.task_type">{{ task.task_type === 'system' ? '系统任务' : '个人事项' }}</div>
            <div class="task-main">
              <div class="task-title-line"><h3>{{ task.title }}</h3><n-tag v-if="task.priority === 'high'" type="error" size="small" :bordered="false">高优先级</n-tag><n-tag v-if="task.status === 'completed'" type="success" size="small" :bordered="false">已完成</n-tag></div>
              <p v-if="task.note" class="task-note">{{ task.note }}</p>
              <p class="task-meta"><span v-if="task.task_type === 'system'">{{ task.inquiry_no || '订单任务' }} · {{ task.stage_name || '当前节点' }}</span><span v-else>个人创建</span><span v-if="task.due_at">截止 {{ formatDueAt(task.due_at) }}</span></p>
            </div>
            <div class="task-actions">
              <n-button v-if="task.task_type === 'system'" size="small" type="primary" @click="openOrder(task.order_id)">进入订单</n-button>
              <template v-else><n-button v-if="task.status !== 'completed'" size="small" @click="openEdit(task)">编辑</n-button><n-button v-if="task.status !== 'completed'" size="small" type="success" secondary @click="handleComplete(task)">完成</n-button><n-button size="small" type="error" secondary @click="handleDelete(task)">删除</n-button></template>
            </div>
          </article>
        </div>
      </n-spin>
    </n-card>

    <n-modal v-model:show="showModal" preset="card" :title="editingTask ? '编辑个人事项' : '新建个人事项'" class="task-modal">
      <n-form ref="formRef" :model="form" :rules="rules" label-placement="top">
        <n-form-item label="事项标题" path="title"><n-input v-model:value="form.title" placeholder="请输入事项标题" maxlength="100" show-count /></n-form-item>
        <n-form-item label="备注"><n-input v-model:value="form.note" type="textarea" placeholder="补充说明（可选）" :autosize="{ minRows: 3, maxRows: 5 }" maxlength="500" /></n-form-item>
        <div class="form-row"><n-form-item label="截止时间"><n-date-picker v-model:value="form.dueAt" type="datetime" clearable /></n-form-item><n-form-item label="优先级"><n-select v-model:value="form.priority" :options="priorityOptions" /></n-form-item></div>
        <div class="modal-actions"><n-button @click="showModal = false">取消</n-button><n-button type="primary" :loading="saving" @click="saveTask">保存</n-button></div>
      </n-form>
    </n-modal>
  </main>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { NAlert, NButton, NCard, NDatePicker, NForm, NFormItem, NInput, NModal, NSelect, NSpin, NTag, useDialog, useMessage } from 'naive-ui'
import { completeManualTask, createManualTask, deleteManualTask, getPersonalTasks, updateManualTask } from '../api/tasks'

const router = useRouter(); const message = useMessage(); const dialog = useDialog(); const formRef = ref(null)
const loading = ref(false); const saving = ref(false); const errorMessage = ref(''); const tasks = ref([])
const summary = ref({ total: 0, pending: 0, today: 0, completed: 0 }); const activeTab = ref('all'); const typeFilter = ref('all')
const showModal = ref(false); const editingTask = ref(null); const form = ref({ title: '', note: '', dueAt: null, priority: 'normal' })
const typeOptions = [{ label: '全部类型', value: 'all' }, { label: '系统任务', value: 'system' }, { label: '个人事项', value: 'manual' }]
const priorityOptions = [{ label: '普通', value: 'normal' }, { label: '高优先级', value: 'high' }]
const rules = { title: { required: true, message: '请输入事项标题', trigger: ['input', 'blur'] } }
const summaryCards = computed(() => [
  { key: 'all', label: '全部', value: summary.value.total, hint: '全部任务' }, { key: 'pending', label: '待处理', value: summary.value.pending, hint: '等待你处理' },
  { key: 'due_today', label: '今日到期', value: summary.value.today, hint: '需要今天完成' }, { key: 'completed', label: '已完成', value: summary.value.completed, hint: '已完成事项' },
])
const visibleTasks = computed(() => tasks.value.filter((task) => {
  const dueToday = task.due_at && new Date(task.due_at).toDateString() === new Date().toDateString()
  const tabMatch = activeTab.value === 'all' || (activeTab.value === 'completed' ? task.status === 'completed' : activeTab.value === 'due_today' ? dueToday && task.status !== 'completed' : task.status !== 'completed')
  return tabMatch && (typeFilter.value === 'all' || task.task_type === typeFilter.value)
}))
const empty = computed(() => !loading.value && !errorMessage.value && visibleTasks.value.length === 0)

function resetForm() { form.value = { title: '', note: '', dueAt: null, priority: 'normal' }; editingTask.value = null }
function openCreate() { resetForm(); showModal.value = true }
function openEdit(task) { editingTask.value = task; form.value = { title: task.title || '', note: task.note || '', dueAt: task.due_at ? new Date(task.due_at).getTime() : null, priority: task.priority || 'normal' }; showModal.value = true }
async function saveTask() {
  try {
    await formRef.value?.validate(); saving.value = true
    const payload = { title: form.value.title.trim(), note: form.value.note?.trim() || null, due_at: form.value.dueAt ? new Date(form.value.dueAt).toISOString() : null, priority: form.value.priority }
    if (editingTask.value) await updateManualTask(editingTask.value.id, payload); else await createManualTask(payload)
    showModal.value = false; message.success(editingTask.value ? '个人事项已更新' : '个人事项已创建'); await fetchTasks()
  } catch (error) { if (error?.response) message.error(error.response?.data?.detail || '保存个人事项失败') } finally { saving.value = false }
}
function confirmAction(content, action) { dialog.warning({ title: '请确认', content, positiveText: '确认', negativeText: '取消', onPositiveClick: action }) }
function handleComplete(task) { confirmAction('完成后该事项会移入已完成，是否继续？', async () => { await completeManualTask(task.id); message.success('个人事项已完成'); await fetchTasks() }) }
function handleDelete(task) { confirmAction('删除后无法恢复，是否删除该个人事项？', async () => { await deleteManualTask(task.id); message.success('个人事项已删除'); await fetchTasks() }) }
function openOrder(orderId) { if (orderId) router.push(`/orders/${orderId}`) }
function formatDueAt(value) { const date = new Date(value); return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) }
async function fetchTasks() {
  loading.value = true; errorMessage.value = ''
  try { const response = await getPersonalTasks(); tasks.value = response.data?.items || []; summary.value = { ...summary.value, ...(response.data?.summary || {}) } }
  catch (error) { tasks.value = []; errorMessage.value = error.response?.data?.detail || '个人代办加载失败，请稍后重试' }
  finally { loading.value = false }
}
onMounted(fetchTasks)
</script>

<style scoped>
.personal-tasks-page { max-width: 1280px; margin: 0 auto; color: #17253a; }.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 20px; margin-bottom: 20px; }.page-heading h1 { margin: 0; font-size: 28px; font-weight: 780; }.page-heading p, .toolbar p { margin: 7px 0 0; color: #71819a; font-size: 13px; }
.summary-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 18px; }.summary-card { display: flex; min-height: 112px; flex-direction: column; align-items: flex-start; justify-content: center; padding: 18px 20px; border: 1px solid #e1e8f1; border-radius: 12px; background: #fff; color: #17253a; text-align: left; cursor: pointer; transition: all .2s ease; }.summary-card:hover, .summary-card.active { border-color: #1b9b72; box-shadow: 0 8px 20px rgba(27,155,114,.1); transform: translateY(-1px); }.summary-label { color: #71819a; font-size: 13px; }.summary-card strong { margin: 5px 0 3px; font-size: 28px; }.summary-hint { color: #9aa8ba; font-size: 12px; }
.tasks-card { border: 1px solid #e1e8f1; border-radius: 14px; box-shadow: 0 10px 28px rgba(30,52,82,.06); }.toolbar { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-bottom: 18px; }.toolbar h2 { margin: 0; font-size: 18px; }.type-filter { width: 150px; }.task-list { border-top: 1px solid #edf1f5; }.task-row { display: flex; align-items: center; gap: 16px; min-height: 90px; padding: 15px 4px; border-bottom: 1px solid #edf1f5; }.task-type { flex: 0 0 76px; padding: 5px 7px; border-radius: 5px; color: #2773b6; background: #edf5ff; font-size: 12px; text-align: center; }.task-type.manual { color: #9b6c1c; background: #fff7e7; }.task-main { min-width: 0; flex: 1; }.task-title-line { display: flex; align-items: center; gap: 8px; }.task-title-line h3 { overflow: hidden; margin: 0; text-overflow: ellipsis; white-space: nowrap; font-size: 15px; }.task-note, .task-meta { margin: 6px 0 0; color: #71819a; font-size: 12px; }.task-note { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }.task-meta { display: flex; gap: 16px; }.task-actions { display: flex; flex: 0 0 auto; gap: 8px; }.state-message { margin: 15px 0; }.empty-state { padding: 55px 20px; color: #71819a; text-align: center; }.empty-state h3 { margin: 12px 0 5px; color: #36455b; }.empty-state p { margin: 0 0 18px; font-size: 13px; }.empty-icon { display: inline-flex; width: 42px; height: 42px; align-items: center; justify-content: center; border-radius: 50%; color: #1b9b72; background: #e7f7f0; font-size: 20px; }.task-modal { width: 560px; }.form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }.modal-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 8px; }
@media (max-width: 760px) { .summary-grid { grid-template-columns: repeat(2, 1fr); }.page-heading, .toolbar { align-items: flex-start; flex-direction: column; }.type-filter, .task-modal { width: 100%; }.task-row { align-items: flex-start; flex-wrap: wrap; }.task-actions { margin-left: 92px; }.form-row { grid-template-columns: 1fr; } }
</style>

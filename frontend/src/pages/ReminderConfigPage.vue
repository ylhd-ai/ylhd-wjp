<template>
  <section class="reminder-config-page">
    <header class="page-heading">
      <div>
        <h1>时限与提醒</h1>
        <p>时限规则独立于流程版本；保存后立即影响当前未完成节点，不补发已成功发送的提醒。</p>
      </div>
      <n-button :loading="loading" @click="loadPage">刷新</n-button>
    </header>

    <n-alert v-if="errorMessage" type="error" closable @close="errorMessage = ''">{{ errorMessage }}</n-alert>
    <n-alert type="warning" :show-icon="false">
      工作日模式：法定节假日历待接入，当前按自然日计算。
    </n-alert>

    <n-card title="节点时限规则" :bordered="false" class="config-card">
      <template #header-extra>
        <n-input v-model:value="keyword" clearable placeholder="筛选节点名称或编码" style="width: 240px" />
      </template>
      <n-data-table :columns="ruleColumns" :data="filteredRules" :loading="loading" :pagination="false" :scroll-x="920" />
    </n-card>

    <n-card title="提醒日志" :bordered="false" class="config-card">
      <template #header-extra><span class="muted">仅记录系统已计算的提醒，不触发外部消息操作</span></template>
      <n-data-table
        :columns="logColumns"
        :data="reminderLogs"
        :loading="logsLoading"
        :pagination="pagination"
        :scroll-x="940"
        @update:page="changeLogPage"
      />
    </n-card>

    <n-modal v-model:show="showEditor" preset="card" title="编辑节点时限" style="width: min(620px, calc(100vw - 32px))">
      <n-form v-if="editingRule" label-placement="top">
        <n-form-item label="节点"><n-text strong>{{ stageName(editingRule) }}</n-text></n-form-item>
        <n-grid :cols="2" :x-gap="16" responsive="screen" item-responsive>
          <n-form-item-gi span="1 s:2" label="处理时限（分钟）">
            <n-input-number v-model:value="editingRule.limit_minutes" :min="1" :max="525600" style="width: 100%" />
          </n-form-item-gi>
          <n-form-item-gi span="1 s:2" label="计算口径">
            <n-radio-group v-model:value="editingRule.calendar_mode">
              <n-space><n-radio value="natural">自然日</n-radio><n-radio value="working_day">工作日</n-radio></n-space>
            </n-radio-group>
          </n-form-item-gi>
          <n-form-item-gi span="1 s:2" label="首次提醒（分钟，可留空）">
            <n-input-number v-model:value="editingRule.first_remind_minutes" :min="0" :max="525599" clearable style="width: 100%" />
          </n-form-item-gi>
          <n-form-item-gi span="1 s:2" label="逾期重复间隔（分钟，可留空）">
            <n-input-number v-model:value="editingRule.overdue_repeat_minutes" :min="1" :max="525600" clearable style="width: 100%" />
          </n-form-item-gi>
        </n-grid>
        <n-form-item label="提醒对象">
          <n-checkbox-group v-model:value="editingRule.recipient_types">
            <n-space><n-checkbox value="assignee">处理人</n-checkbox><n-checkbox value="creator">发起人</n-checkbox><n-checkbox value="admin">管理员</n-checkbox></n-space>
          </n-checkbox-group>
        </n-form-item>
      </n-form>
      <template #footer>
        <n-space justify="end"><n-button @click="showEditor = false">取消</n-button><n-button type="primary" :loading="saving" @click="saveRule">保存规则</n-button></n-space>
      </template>
    </n-modal>
  </section>
</template>

<script setup>
import { computed, h, onMounted, ref } from 'vue'
import {
  NAlert, NButton, NCard, NCheckbox, NCheckboxGroup, NDataTable, NForm, NFormItem, NFormItemGi,
  NGrid, NInput, NInputNumber, NModal, NRadio, NRadioGroup, NSpace, NTag, NText, useMessage,
} from 'naive-ui'
import { getReminderLogs, getSlaRules, updateSlaRule } from '../api/config'

const message = useMessage()
const loading = ref(false)
const logsLoading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const keyword = ref('')
const rules = ref([])
const reminderLogs = ref([])
const showEditor = ref(false)
const editingRule = ref(null)
const logPage = ref(1)
const logTotal = ref(0)
const pageSize = 10

const filteredRules = computed(() => {
  const search = keyword.value.trim().toLowerCase()
  if (!search) return rules.value
  return rules.value.filter(rule => `${stageName(rule)} ${rule.stage_code || ''}`.toLowerCase().includes(search))
})
const pagination = computed(() => ({ page: logPage.value, pageSize, itemCount: logTotal.value, showSizePicker: false }))
const ruleColumns = [
  { title: '节点', key: 'stage_name', minWidth: 220, render: row => stageName(row) },
  { title: '时限', key: 'limit_minutes', width: 120, render: row => `${row.limit_minutes} 分钟` },
  { title: '口径', key: 'calendar_mode', width: 110, render: row => row.calendar_mode === 'working_day' ? '工作日' : '自然日' },
  { title: '首次提醒', key: 'first_remind_minutes', width: 130, render: row => row.first_remind_minutes == null ? '未设置' : `${row.first_remind_minutes} 分钟` },
  { title: '逾期频率', key: 'overdue_repeat_minutes', width: 130, render: row => row.overdue_repeat_minutes == null ? '不重复' : `${row.overdue_repeat_minutes} 分钟` },
  { title: '提醒对象', key: 'recipient_types', minWidth: 160, render: row => recipientLabel(row.recipient_types) },
  { title: '操作', key: 'actions', width: 88, fixed: 'right', render: row => h(NButton, { size: 'small', onClick: () => openEditor(row) }, { default: () => '编辑' }) },
]
const logColumns = [
  { title: '询案号', key: 'inquiry_no', minWidth: 130, render: row => row.inquiry_no || row.order_inquiry_no || `订单 #${row.order_id || '-'}` },
  { title: '节点', key: 'stage_name', minWidth: 180, render: row => stageName(row) },
  { title: '触发类型', key: 'reminder_type', width: 110, render: row => row.reminder_type === 'overdue' ? '逾期提醒' : '到期提醒' },
  { title: '收件人数', key: 'recipient_count', width: 100, render: row => row.recipient_count ?? (row.recipients || []).length },
  { title: '创建时间', key: 'created_at', width: 180, render: row => row.created_at || '-' },
  { title: 'Outbox 状态', key: 'outbox_status', width: 130, render: row => h(NTag, { size: 'small', type: row.outbox_status === 'sent' ? 'success' : 'default' }, { default: () => row.outbox_status || (row.outbox_id ? '待处理' : '未入队') }) },
]

function stageName(rule) {
  return rule.stage_name || rule.stage_label || rule.stage_code || '未命名节点'
}
function recipientLabel(recipients = []) {
  const names = { assignee: '处理人', creator: '发起人', admin: '管理员' }
  return recipients.length ? recipients.map(item => names[item] || item).join('、') : '未设置'
}
function errorDetail(error, fallback) {
  return error.response?.data?.detail || fallback
}
function normalizeRule(rule) {
  return {
    ...rule,
    calendar_mode: rule.calendar_mode || 'natural',
    recipient_types: [...(rule.recipient_types || [])],
    first_remind_minutes: rule.first_remind_minutes ?? null,
    overdue_repeat_minutes: rule.overdue_repeat_minutes ?? null,
  }
}
async function loadRules() {
  const response = await getSlaRules()
  rules.value = (response.data || []).map(normalizeRule)
}
async function loadLogs() {
  logsLoading.value = true
  try {
    const response = await getReminderLogs({ page: logPage.value, page_size: pageSize })
    reminderLogs.value = response.data?.items || response.data || []
    logTotal.value = response.data?.total ?? reminderLogs.value.length
  } catch (error) {
    errorMessage.value = errorDetail(error, '提醒日志加载失败。')
  } finally {
    logsLoading.value = false
  }
}
async function loadPage() {
  loading.value = true
  errorMessage.value = ''
  try {
    await Promise.all([loadRules(), loadLogs()])
  } catch (error) {
    errorMessage.value = errorDetail(error, '时限规则加载失败。')
  } finally {
    loading.value = false
  }
}
function openEditor(rule) {
  editingRule.value = normalizeRule({ ...rule })
  showEditor.value = true
}
async function saveRule() {
  saving.value = true
  try {
    const response = await updateSlaRule(editingRule.value.stage_code, {
      limit_minutes: editingRule.value.limit_minutes,
      calendar_mode: editingRule.value.calendar_mode,
      first_remind_minutes: editingRule.value.first_remind_minutes,
      overdue_repeat_minutes: editingRule.value.overdue_repeat_minutes,
      recipient_types: editingRule.value.recipient_types,
    })
    const updated = normalizeRule(response.data)
    rules.value = rules.value.map(rule => rule.stage_code === updated.stage_code ? updated : rule)
    showEditor.value = false
    message.success('时限规则已保存并立即生效')
  } catch (error) {
    errorMessage.value = errorDetail(error, '规则保存失败。')
  } finally {
    saving.value = false
  }
}
function changeLogPage(page) {
  logPage.value = page
  loadLogs()
}

onMounted(loadPage)
</script>

<style scoped>
.reminder-config-page { display: grid; gap: 18px; color: #182334; }
.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 18px; }
.page-heading h1 { margin: 0; font-size: 28px; }
.page-heading p, .muted { margin: 8px 0 0; color: #6b7c95; font-size: 13px; }
:deep(.config-card) { border: 1px solid #e3eaf2; border-radius: 14px; box-shadow: 0 10px 28px rgba(36, 61, 88, .06); }
@media (max-width: 680px) { .page-heading { align-items: flex-start; flex-direction: column; } }
</style>

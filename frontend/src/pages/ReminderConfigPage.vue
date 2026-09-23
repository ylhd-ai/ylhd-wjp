<template>
  <section class="reminder-config-page">
    <header class="page-heading">
      <div>
        <h1>时限与提醒</h1>
        <p>统一维护各阶段节点时限和提醒对象；日志只展示系统计算出的逾期异常提醒。</p>
      </div>
      <n-button :loading="loading" @click="loadPage">刷新</n-button>
    </header>

    <n-alert v-if="errorMessage" type="error" closable @close="errorMessage = ''">{{ errorMessage }}</n-alert>
    <n-alert type="warning" :show-icon="false">
      工作日模式：法定节假日历待接入，当前按自然日计算。
    </n-alert>
    <WorkCalendarAdmin />

    <n-card title="阶段时限配置" :bordered="false" class="config-card">
      <template #header-extra>
        <n-input v-model:value="keyword" clearable placeholder="筛选节点名称或编码" style="width: 240px" />
      </template>
      <n-collapse v-model:expanded-names="expandedPhases" accordion class="sla-phases">
        <n-collapse-item v-for="phase in phases" :key="phase.id" :name="phase.id">
          <template #header>
            <div class="phase-header">
              <strong>{{ phase.label }}</strong>
              <span>{{ phase.rules.length }} 个节点</span>
            </div>
          </template>
          <div class="phase-rules">
            <div v-for="rule in phase.rules" :key="rule.stage_code" class="sla-rule-row">
              <div class="rule-name">
                <strong>{{ stageName(rule) }}</strong>
                <small>修改人：{{ rule.updated_by_name || '系统初始化' }} · 修改时间：{{ formatTime(rule.updated_at) }}</small>
              </div>
              <div class="rule-summary">
                <span><b>处理时限</b>{{ minuteLabel(rule.limit_minutes) }}</span>
                <span><b>首次提醒</b>{{ minuteLabel(rule.first_remind_minutes, '未设置') }}</span>
                <span><b>逾期重复</b>{{ minuteLabel(rule.overdue_repeat_minutes, '不重复') }}</span>
                <span><b>提醒对象</b>{{ recipientLabel(rule.recipient_types) }}</span>
              </div>
              <n-button size="small" secondary @click="openEditor(rule)">编辑</n-button>
            </div>
            <n-empty v-if="!phase.rules.length" description="暂无匹配节点" />
          </div>
        </n-collapse-item>
      </n-collapse>
    </n-card>

    <n-card title="异常提醒日志" :bordered="false" class="config-card">
      <template #header-extra><span class="muted">仅展示逾期异常提醒，不展示正常到期提醒</span></template>
      <n-data-table
        :columns="logColumns"
        :data="reminderLogs"
        :loading="logsLoading"
        :pagination="pagination"
        :scroll-x="1160"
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
  NAlert, NButton, NCard, NCheckbox, NCheckboxGroup, NCollapse, NCollapseItem, NDataTable,
  NEmpty, NForm, NFormItem, NFormItemGi, NGrid, NInput, NInputNumber, NModal, NRadio,
  NRadioGroup, NSpace, NTag, NText, useMessage,
} from 'naive-ui'
import { getReminderLogs, getSlaRules, updateSlaRule } from '../api/config'
import WorkCalendarAdmin from '../components/WorkCalendarAdmin.vue'
import { formatDateTime } from '../utils/time'

const message = useMessage()
const loading = ref(false)
const logsLoading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const keyword = ref('')
const rules = ref([])
const reminderLogs = ref([])
const expandedPhases = ref([])
const showEditor = ref(false)
const editingRule = ref(null)
const logPage = ref(1)
const logTotal = ref(0)
const pageSize = 10

const phaseLabels = { 1: '询案阶段', 2: '立项开发阶段', 3: 'PMC 阶段', 4: '生产阶段', 5: '出货阶段', 6: '结案完成阶段' }
const phases = computed(() => {
  const search = keyword.value.trim().toLowerCase()
  const grouped = new Map()
  rules.value.forEach(rule => {
    const searchable = [stageName(rule), rule.stage_code || ''].join(' ').toLowerCase()
    if (search && !searchable.includes(search)) return
    const id = rule.parent_node_id || 0
    if (!grouped.has(id)) grouped.set(id, [])
    grouped.get(id).push(rule)
  })
  return [...grouped.entries()]
    .sort(([left], [right]) => left - right)
    .map(([id, items]) => ({ id, label: phaseLabels[id] || '其他阶段', rules: items }))
})
const pagination = computed(() => ({ page: logPage.value, pageSize, itemCount: logTotal.value, showSizePicker: false }))
const logColumns = [
  { title: '询案号', key: 'inquiry_no', minWidth: 130, render: row => row.inquiry_no || '订单 #' + (row.order_id || '-') },
  { title: '立项号', key: 'project_no', minWidth: 120, render: row => row.project_no || '未填写' },
  { title: '阶段', key: 'phase_name', minWidth: 130, render: row => row.phase_name || '未配置' },
  { title: '节点', key: 'stage_name', minWidth: 180, render: row => row.stage_name || row.stage_code || '未配置' },
  { title: '处理人', key: 'assignees', minWidth: 140, render: row => row.assignees?.join('、') || '未配置' },
  { title: '触发类型', key: 'reminder_type', width: 110, render: row => row.reminder_type === 'overdue' ? '逾期提醒' : '异常提醒' },
  { title: '逾期时间', key: 'deadline_at', width: 170, render: row => formatTime(row.deadline_at) },
  { title: '提醒触发时间', key: 'trigger_at', width: 170, render: row => formatTime(row.trigger_at) },
  { title: '提醒状态', key: 'outbox_status', width: 110, render: row => h(NTag, { size: 'small', type: statusType(row) }, { default: () => statusLabel(row) }) },
]

function stageName(rule) {
  return rule.stage_name || rule.stage_label || rule.stage_code || '未命名节点'
}
function formatTime(value) {
  return formatDateTime(value)
}
function minuteLabel(minutes, emptyLabel = '未设置') {
  return minutes == null ? emptyLabel : minutes + ' 分钟'
}
function recipientLabel(recipients = []) {
  const names = { assignee: '处理人', creator: '发起人', admin: '管理员' }
  return recipients.length ? recipients.map(item => names[item] || item).join('、') : '未设置'
}
function statusLabel(row) {
  return ({ sent: '已发送', pending: '待处理', failed: '发送失败' })[row.outbox_status] || (row.outbox_id ? '待处理' : '未入队')
}
function statusType(row) {
  return row.outbox_status === 'sent' ? 'success' : row.outbox_status === 'failed' ? 'error' : 'default'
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
.phase-header { display: flex; align-items: center; justify-content: space-between; width: 100%; gap: 12px; }
.phase-header span, .rule-name small { color: #8290a4; font-size: 12px; }
.phase-rules { display: grid; gap: 10px; padding: 2px 4px 4px; }
.sla-rule-row { display: grid; grid-template-columns: minmax(180px, 1.15fr) minmax(0, 2.5fr) auto; align-items: center; gap: 18px; padding: 14px 16px; border: 1px solid #edf1f5; border-radius: 10px; background: #fbfcfe; }
.rule-name { display: grid; gap: 6px; }
.rule-name small { line-height: 1.5; }
.rule-summary { display: flex; flex-wrap: wrap; gap: 8px 20px; color: #46566e; font-size: 13px; }
.rule-summary span { display: inline-flex; gap: 5px; }
.rule-summary b { color: #8290a4; font-weight: 400; }
@media (max-width: 900px) { .sla-rule-row { grid-template-columns: 1fr auto; } .rule-summary { grid-column: 1 / -1; grid-row: 2; } }
@media (max-width: 680px) { .page-heading { align-items: flex-start; flex-direction: column; } .sla-rule-row { grid-template-columns: 1fr; } .rule-summary { grid-column: auto; grid-row: auto; } }
</style>

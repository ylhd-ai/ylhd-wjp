<template>
  <section class="reminder-config-shell">
    <header class="page-heading">
      <div>
        <span class="eyebrow">管理配置</span>
        <h1>时限与提醒</h1>
        <p>统一维护节点时限、工作日历和异常提醒规则，让每个流程节点的责任和时间边界清晰可见。</p>
      </div>
      <div class="heading-actions">
        <n-button secondary @click="activeTab = 'logs'">查看异常提醒日志</n-button>
        <n-button type="primary" :loading="loading" @click="loadPage">刷新配置</n-button>
      </div>
    </header>

    <n-alert v-if="errorMessage" type="error" closable @close="errorMessage = ''">{{ errorMessage }}</n-alert>
    <n-alert type="warning" :show-icon="false" class="working-time-notice">
      当前按工作日历计算时限，默认工作时间为 08:00-12:00、13:00-18:00，午休时间不计入时限。
    </n-alert>

    <section class="summary-grid" aria-label="配置摘要">
      <article v-for="item in summaryItems" :key="item.label" class="summary-card">
        <span class="summary-label">{{ item.label }}</span>
        <strong>{{ item.value }}</strong>
        <small>{{ item.hint }}</small>
      </article>
    </section>

    <nav class="config-tabs" role="tablist" aria-label="时限提醒配置分类">
      <button
        v-for="tab in tabs"
        :key="tab.key"
        :class="['config-tab', { active: activeTab === tab.key }, { 'default-tab': tab.key === 'node' }]"
        type="button"
        role="tab"
        :aria-selected="activeTab === tab.key"
        @click="activeTab = tab.key"
      >
        <span>{{ tab.label }}</span>
        <small>{{ tab.hint }}</small>
      </button>
    </nav>

    <section v-if="activeTab === 'node'" class="content-card node-config-card">
      <div class="content-card-header">
        <div>
          <span class="eyebrow">节点时限</span>
          <h2>阶段时限配置</h2>
          <p>按阶段维护处理时限、首次提醒、逾期重复和提醒对象。</p>
        </div>
        <n-input v-model:value="keyword" clearable placeholder="筛选节点名称或编码" class="node-search" />
      </div>

      <n-collapse v-model:expanded-names="expandedPhases" accordion class="sla-phases">
        <n-collapse-item v-for="phase in phases" :key="phase.id" :name="phase.id">
          <template #header>
            <div class="phase-header">
              <div>
                <strong>{{ phase.label }}</strong>
                <small>{{ phase.description }}</small>
              </div>
              <span class="phase-count">{{ phase.rules.length }} 个节点</span>
            </div>
          </template>
          <div class="phase-rules">
            <div v-for="rule in phase.rules" :key="rule.stage_code" class="sla-rule-row">
              <div class="rule-name">
                <strong>{{ stageName(rule) }}</strong>
                <small>修改人：{{ rule.updated_by_name || '系统初始化' }} · {{ formatTime(rule.updated_at) }}</small>
              </div>
              <div class="rule-summary">
                <span><b>处理时限</b>{{ minuteLabel(rule.limit_minutes) }}</span>
                <span><b>首次提醒</b>{{ minuteLabel(rule.first_remind_minutes, '未设置') }}</span>
                <span><b>逾期重复</b>{{ minuteLabel(rule.overdue_repeat_minutes, '不重复') }}</span>
                <span><b>提醒对象</b>{{ recipientLabel(rule.recipient_types) }}</span>
                <span><b>工作日历</b>{{ calendarLabel(rule.calendar_id) }}</span>
              </div>
              <n-button size="small" secondary @click="openEditor(rule)">编辑规则</n-button>
            </div>
            <n-empty v-if="!phase.rules.length" description="暂无匹配节点" />
          </div>
        </n-collapse-item>
      </n-collapse>
    </section>

    <section v-else-if="activeTab === 'calendar'" class="tab-content">
      <WorkCalendarAdmin view="calendar" />
    </section>

    <section v-else-if="activeTab === 'holiday'" class="tab-content">
      <div class="content-card holiday-intro">
        <div>
          <span class="eyebrow">节假日与批量调整</span>
          <h2>维护年度工作日例外</h2>
          <p>管理员可以手工维护节假日、调休工作日和特殊班次，也可以导入表格文件批量调整。</p>
        </div>
        <div class="holiday-steps">
          <span><b>1</b>导入校验</span>
          <span><b>2</b>预览差异</span>
          <span><b>3</b>确认发布</span>
        </div>
      </div>
      <WorkCalendarAdmin view="holiday" />
    </section>

    <section class="content-card log-card">
      <div class="content-card-header log-header">
        <div>
          <span class="eyebrow">运行结果</span>
          <h2>异常提醒日志</h2>
          <p>仅展示逾期异常提醒，不展示正常到期提醒。</p>
        </div>
        <n-button v-if="activeTab === 'logs'" secondary :loading="logsLoading" @click="loadLogs">刷新日志</n-button>
      </div>
      <n-data-table
        :columns="logColumns"
        :data="reminderLogs"
        :loading="logsLoading"
        :pagination="pagination"
        :scroll-x="1160"
        @update:page="changeLogPage"
      />
    </section>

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
          <n-form-item-gi span="1 s:2" label="适用工作日历">
            <n-select v-model:value="editingRule.calendar_id" :options="calendarOptions" clearable placeholder="跟随系统默认日历" />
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
  NAlert, NButton, NCheckbox, NCheckboxGroup, NCollapse, NCollapseItem, NDataTable,
  NEmpty, NForm, NFormItem, NFormItemGi, NGrid, NInput, NInputNumber, NModal, NRadio,
  NRadioGroup, NSpace, NTag, NText, useMessage,
} from 'naive-ui'
import { getReminderLogs, getSlaRules, getWorkCalendars, updateSlaRule } from '../api/config'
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
const calendars = ref([])
const expandedPhases = ref([])
const activeTab = ref('node')
const showEditor = ref(false)
const editingRule = ref(null)
const logPage = ref(1)
const logTotal = ref(0)
const pageSize = 10
const calendarOptions = computed(() => calendars.value.map(item => ({ label: item.is_default ? `${item.name}（系统默认）` : item.name, value: item.id })))

const tabs = [
  { key: 'node', label: '节点时限', hint: '阶段规则' },
  { key: 'calendar', label: '工作日历', hint: '班制模板' },
  { key: 'holiday', label: '节假日与批量调整', hint: '例外日期' },
  { key: 'logs', label: '异常提醒日志', hint: '逾期结果' },
]
const phaseLabels = {
  1: { label: '询案阶段', description: '从询案发起到立项开发前的节点规则' },
  2: { label: '立项开发阶段', description: '立项资料和项目开发相关节点规则' },
  3: { label: 'PMC 阶段', description: 'PMC 运算、物料和生产计划相关节点规则' },
  4: { label: '生产阶段', description: '生产执行和质量检验相关节点规则' },
  5: { label: '出货阶段', description: '出货申请、财务复核和发运相关节点规则' },
  6: { label: '结案完成阶段', description: '订单结案和资料归档相关节点规则' },
}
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
    .map(([id, items]) => ({
      id,
      ...(phaseLabels[id] || { label: '其他阶段', description: '未归类的节点规则' }),
      rules: items,
    }))
})
const summaryItems = computed(() => [
  { label: '默认工作日历', value: '公司默认日历', hint: '统一计算工作时间' },
  { label: '当前工作时段', value: '08:00-12:00 / 13:00-18:00', hint: '午休不计入时限' },
  { label: '有效节点规则', value: `${rules.value.length} 个`, hint: '按阶段维护' },
  { label: '待处理异常提醒', value: `${logTotal.value} 条`, hint: '仅显示逾期异常' },
])
const pagination = computed(() => ({ page: logPage.value, pageSize, itemCount: logTotal.value, showSizePicker: false }))
const logColumns = [
  { title: '询案号', key: 'inquiry_no', minWidth: 130, render: row => row.inquiry_no || '订单 #' + (row.order_id || '-') },
  { title: '立项号', key: 'project_no', minWidth: 120, render: row => row.project_no || '未填写' },
  { title: '阶段', key: 'phase_name', minWidth: 130, render: row => row.phase_name || '未配置' },
  { title: '节点', key: 'stage_name', minWidth: 180, render: row => row.stage_name || row.stage_code || '未配置' },
  { title: '处理人', key: 'assignees', minWidth: 140, render: row => row.assignees?.join('、') || '未配置' },
  { title: '触发类型', key: 'reminder_type', width: 110, render: row => row.reminder_type === 'overdue' ? '逾期提醒' : '异常提醒' },
  { title: '提醒触发时间', key: 'trigger_at', width: 170, render: row => formatTime(row.trigger_at || row.deadline_at) },
  { title: '原提醒时间', key: 'deadline_at', width: 170, render: row => formatTime(row.deadline_at) },
  { title: '提醒状态', key: 'outbox_status', width: 110, render: row => h(NTag, { size: 'small', type: statusType(row) }, { default: () => statusLabel(row) }) },
]

function stageName(rule) {
  return rule.stage_name || rule.stage_label || rule.stage_code || '未命名节点'
}
function formatTime(value) {
  return formatDateTime(value)
}
function calendarLabel(calendarId) {
  return calendars.value.find(item => item.id === calendarId)?.name || '系统默认日历'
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
    calendar_id: rule.calendar_id ?? null,
  }
}
async function loadCalendars() {
  const response = await getWorkCalendars()
  calendars.value = response.data || []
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
    await Promise.all([loadRules(), loadCalendars(), loadLogs()])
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
      calendar_id: editingRule.value.calendar_mode === 'working_day' ? editingRule.value.calendar_id : null,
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
.reminder-config-shell { display: grid; gap: 18px; color: #172b45; }
.page-heading { display: flex; align-items: flex-start; justify-content: space-between; gap: 20px; }
.eyebrow { display: block; color: #6d8098; font-size: 12px; letter-spacing: .04em; }
.page-heading h1, .content-card h2 { margin: 5px 0 0; color: #172b45; }
.page-heading h1 { font-size: 28px; line-height: 1.25; }
.page-heading p, .content-card-header p { margin: 8px 0 0; color: #6d8098; font-size: 13px; line-height: 1.6; }
.heading-actions { display: flex; gap: 10px; flex-wrap: wrap; }
.working-time-notice { border: 1px solid #cfe7da; background: #f1fbf5; color: #28684c; }
.summary-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.summary-card { display: grid; gap: 8px; min-height: 118px; padding: 18px; border: 1px solid #dfe8f1; border-radius: 12px; background: #fff; box-shadow: 0 8px 24px rgba(36, 61, 88, .05); }
.summary-label, .summary-card small { color: #70829a; font-size: 12px; }
.summary-card strong { color: #173a63; font-size: 20px; }
.summary-card small { line-height: 1.4; }
.config-tabs { display: flex; gap: 6px; overflow-x: auto; border-bottom: 1px solid #dfe8f1; }
.config-tab { display: grid; gap: 4px; min-width: 136px; padding: 12px 14px; border: 0; border-bottom: 3px solid transparent; background: transparent; color: #70829a; text-align: left; cursor: pointer; }
.config-tab span { font-size: 14px; font-weight: 600; }
.config-tab small { font-size: 11px; }
.config-tab:hover, .config-tab.active { color: #0b8a61; }
.config-tab.active { border-bottom-color: #0b8a61; background: #f4fbf7; }
.content-card { border: 1px solid #dfe8f1; border-radius: 14px; background: #fff; box-shadow: 0 10px 28px rgba(36, 61, 88, .06); }
.content-card-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; padding: 22px 24px 18px; }
.content-card-header h2 { font-size: 20px; }
.node-search { width: 250px; }
.sla-phases { padding: 0 14px 12px; }
.phase-header { display: flex; align-items: center; justify-content: space-between; width: 100%; gap: 12px; }
.phase-header div { display: grid; gap: 4px; }
.phase-header small, .phase-count { color: #7b8da3; font-size: 12px; }
.phase-count { padding: 4px 9px; border-radius: 999px; background: #eef4fa; }
.phase-rules { display: grid; gap: 10px; padding: 2px 4px 4px; }
.sla-rule-row { display: grid; grid-template-columns: minmax(180px, 1.15fr) minmax(0, 2.5fr) auto; align-items: center; gap: 18px; padding: 14px 16px; border: 1px solid #e8eef4; border-radius: 10px; background: #fbfcfe; }
.rule-name { display: grid; gap: 6px; }
.rule-name small { color: #8290a4; font-size: 12px; line-height: 1.5; }
.rule-summary { display: flex; flex-wrap: wrap; gap: 8px 20px; color: #46566e; font-size: 13px; }
.rule-summary span { display: inline-flex; gap: 5px; }
.rule-summary b { color: #8290a4; font-weight: 400; }
.holiday-intro { display: flex; align-items: center; justify-content: space-between; gap: 20px; padding: 22px 24px; }
.holiday-intro p { margin: 8px 0 0; color: #6d8098; font-size: 13px; }
.holiday-steps { display: flex; gap: 10px; flex-wrap: wrap; }
.holiday-steps span { display: inline-flex; align-items: center; gap: 6px; padding: 8px 10px; border-radius: 8px; background: #eef4fa; color: #4d6480; font-size: 12px; }
.holiday-steps b { display: inline-grid; place-items: center; width: 20px; height: 20px; border-radius: 50%; background: #0b8a61; color: #fff; }
.log-card { overflow: hidden; }
.log-header { border-bottom: 1px solid #edf2f6; }
.log-card :deep(.n-data-table) { border-radius: 0 0 14px 14px; }
.log-card :deep(.n-data-table-th) { background: #f7f9fc; color: #70829a; font-weight: 600; }
.tab-content { display: grid; gap: 14px; }
@media (max-width: 980px) { .summary-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } .sla-rule-row { grid-template-columns: 1fr auto; } .rule-summary { grid-column: 1 / -1; grid-row: 2; } }
@media (max-width: 680px) { .page-heading, .content-card-header, .holiday-intro { flex-direction: column; } .heading-actions, .node-search { width: 100%; } .heading-actions :deep(.n-button) { flex: 1; } .summary-grid { grid-template-columns: 1fr; } .sla-rule-row { grid-template-columns: 1fr; } .rule-summary { grid-column: auto; grid-row: auto; } }
</style>

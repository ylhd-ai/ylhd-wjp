<template>
  <section class="reminder-config-shell">
    <PageScrollFrame>
    <template #fixed>
    <PageContext class="compact-page-context">

    <header class="page-heading">
      <div>
        <span class="eyebrow">管理配置</span>
        <h1>时限与提醒</h1>
        <p>统一维护节点时限、工作日历和异常提醒规则，让每个流程节点的责任和时间边界清晰可见。</p>
      </div>
      <div class="heading-actions">
        <n-button type="primary" :loading="loading" @click="runWithPreservedScroll(loadPage)">刷新配置</n-button>
      </div>
    </header>
    </PageContext>
    </template>

    <n-alert v-if="errorMessage" type="error" closable @close="errorMessage = ''">{{ errorMessage }}</n-alert>
    <n-alert type="warning" :show-icon="false" class="working-time-notice">
      当前按工作日历计算时限，默认工作时间为 08:00-12:00、13:30-17:30，午休时间不计入时限。
    </n-alert>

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
      <div class="escalation-defaults">
        <div class="escalation-intro">
          <span>逾期升级默认策略</span>
          <strong>节点未单独设置时使用</strong>
          <small>二级、三级提醒默认关闭；启用后按处理人上级逐级通知。</small>
        </div>
        <div class="escalation-values">
          <label class="escalation-value">
            <span>二级提醒</span>
            <n-input-number v-model:value="escalationDefaults.second_delay_minutes" :min="1" :max="525600" size="small" />
            <small>分钟后</small>
          </label>
          <span class="escalation-separator" aria-hidden="true"></span>
          <label class="escalation-value">
            <span>三级提醒</span>
            <small>再延迟</small>
            <n-input-number v-model:value="escalationDefaults.third_delay_minutes" :min="1" :max="525600" size="small" />
            <small>分钟</small>
            <em>累计 {{ escalationDefaults.second_delay_minutes + escalationDefaults.third_delay_minutes }} 分钟后</em>
          </label>
        </div>
        <div class="escalation-action">
          <n-button size="small" type="primary" :loading="savingDefaults" @click="saveEscalationDefaults">保存默认策略</n-button>
        </div>
      </div>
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
                <span :class="['escalation-status', { active: rule.second_escalation_enabled || rule.third_escalation_enabled }]">升级提醒：{{ escalationStatusLabel(rule) }}</span>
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
      <WorkCalendarAdmin view="holiday" />
    </section>

    <section v-else-if="activeTab === 'logs'" class="content-card log-card">
      <div class="content-card-header log-header">
        <div>
          <span class="eyebrow">运行结果</span>
          <h2>异常提醒日志</h2>
          <p>仅展示逾期异常提醒，不展示正常到期提醒。</p>
        </div>
        <n-button v-if="activeTab === 'logs'" secondary :loading="logsLoading" @click="runWithPreservedScroll(loadLogs)">刷新日志</n-button>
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
          <n-form-item-gi span="1 s:2" label="二级逾期升级">
            <n-space vertical style="width: 100%">
              <n-switch :value="editingRule.second_escalation_enabled" @update:value="setEscalationEnabled('second', $event)">启用二级提醒</n-switch>
              <n-input-number v-if="editingRule.second_escalation_enabled" v-model:value="editingRule.second_escalation_delay_minutes" :min="1" :max="525600" style="width: 100%" />
              <n-select v-if="editingRule.second_escalation_enabled" v-model:value="editingRule.second_recipient_mode" :options="recipientModeOptions(2)" />
              <n-select v-if="editingRule.second_escalation_enabled && editingRule.second_recipient_mode === 'manual'" v-model:value="editingRule.second_manual_recipient_user_ids" multiple :options="userOptions" placeholder="至少选择一名提醒人" />
            </n-space>
          </n-form-item-gi>
          <n-form-item-gi span="1 s:2" label="三级逾期升级">
            <n-space vertical style="width: 100%">
              <n-switch :value="editingRule.third_escalation_enabled" @update:value="setEscalationEnabled('third', $event)">启用三级提醒</n-switch>
              <n-input-number v-if="editingRule.third_escalation_enabled" v-model:value="editingRule.third_escalation_delay_minutes" :min="1" :max="525600" style="width: 100%" />
              <n-select v-if="editingRule.third_escalation_enabled" v-model:value="editingRule.third_recipient_mode" :options="recipientModeOptions(3)" />
              <n-select v-if="editingRule.third_escalation_enabled && editingRule.third_recipient_mode === 'manual'" v-model:value="editingRule.third_manual_recipient_user_ids" multiple :options="userOptions" placeholder="至少选择一名提醒人" />
            </n-space>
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
  </PageScrollFrame>
  </section>
</template>

<script setup>
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { computed, h, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert, NButton, NCheckbox, NCheckboxGroup, NCollapse, NCollapseItem, NDataTable,
  NEmpty, NForm, NFormItem, NFormItemGi, NGrid, NInput, NInputNumber, NModal, NRadio,
  NRadioGroup, NSelect, NSpace, NSwitch, NTag, NText, useMessage,
} from 'naive-ui'
import { getAdminUsers } from '../api/config'
import { getReminderEscalationSettings, getReminderLogs, getSlaRules, getWorkCalendars, updateReminderEscalationSettings, updateSlaRule } from '../api/config'
import WorkCalendarAdmin from '../components/WorkCalendarAdmin.vue'
import { formatDateTime } from '../utils/time'
import { runWithPreservedScroll } from '../utils/scroll-position'

const message = useMessage()
const route = useRoute()
const router = useRouter()
const loading = ref(false)
const logsLoading = ref(false)
const saving = ref(false)
const savingDefaults = ref(false)
const errorMessage = ref('')
const keyword = ref('')
const rules = ref([])
const reminderLogs = ref([])
const calendars = ref([])
const users = ref([])
const escalationDefaults = ref({ second_delay_minutes: 60, third_delay_minutes: 120 })
const expandedPhases = ref([])
const activeTab = ref(route.query.tab || 'node')
const showEditor = ref(false)
const editingRule = ref(null)
const logPage = ref(1)
const logTotal = ref(0)
const pageSize = 10
const calendarOptions = computed(() => calendars.value.map(item => ({ label: item.is_default ? `${item.name}（系统默认）` : item.name, value: item.id })))
const userOptions = computed(() => users.value.filter(user => user.is_active !== false && user.wecom_status !== 0).map(user => ({ label: `${user.display_name} · ${user.wecom_userid}`, value: user.id })))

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
  { title: '完成时间', key: 'completed_at', width: 170, render: row => formatTime(row.completed_at) },
  { title: '当前状态', key: 'current_status', width: 120, render: row => h(NTag, { size: 'small', type: currentStatusType(row.current_status) }, { default: () => row.current_status || '处理中' }) },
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
function escalationStatusLabel(rule) {
  const enabledLevels = []
  if (rule.second_escalation_enabled) enabledLevels.push(`二级 +${rule.second_escalation_delay_minutes} 分钟`)
  if (rule.third_escalation_enabled) enabledLevels.push(`三级 +${rule.third_escalation_delay_minutes} 分钟`)
  return enabledLevels.length ? enabledLevels.join(' · ') : '未开启'
}
function currentStatusType(status) {
  if (status === '已完成') return 'success'
  if (status === '处理中' || status === '已暂停') return 'warning'
  if (status === '逾期未完成' || status === '已驳回' || status === '已终止' || status === '已取消') return 'error'
  return 'default'
}
function errorDetail(error, fallback) {
  return error.response?.data?.detail || error.message || fallback
}
function normalizeRule(rule) {
  return {
    ...rule,
    calendar_mode: rule.calendar_mode || 'natural',
    recipient_types: [...(rule.recipient_types || [])],
    first_remind_minutes: rule.first_remind_minutes ?? null,
    overdue_repeat_minutes: rule.overdue_repeat_minutes ?? null,
    calendar_id: rule.calendar_id ?? null,
    second_escalation_enabled: rule.second_escalation_enabled ?? false,
    second_escalation_delay_minutes: rule.second_escalation_delay_minutes ?? escalationDefaults.value.second_delay_minutes,
    second_recipient_mode: rule.second_recipient_mode || 'wecom_leader',
    second_manual_recipient_user_ids: [...(rule.second_manual_recipient_user_ids || [])],
    third_escalation_enabled: rule.third_escalation_enabled ?? false,
    third_escalation_delay_minutes: rule.third_escalation_delay_minutes ?? escalationDefaults.value.third_delay_minutes,
    third_recipient_mode: rule.third_recipient_mode || 'wecom_leader',
    third_manual_recipient_user_ids: [...(rule.third_manual_recipient_user_ids || [])],
  }
}
function recipientModeOptions(level) {
  return [
    { label: level === 2 ? '处理人直属上级（企微自动获取）' : '处理人二级上级（企微自动获取）', value: 'wecom_leader' },
    { label: '手动指定人员', value: 'manual' },
  ]
}
async function loadCalendars() {
  const response = await getWorkCalendars()
  calendars.value = response.data || []
}
async function loadRules() {
  const response = await getSlaRules()
  rules.value = (response.data || []).map(normalizeRule)
}
async function loadEscalationSettings() {
  const response = await getReminderEscalationSettings()
  escalationDefaults.value = {
    second_delay_minutes: response.data?.second_delay_minutes ?? 60,
    third_delay_minutes: response.data?.third_delay_minutes ?? 120,
  }
}
async function loadUsers() {
  const response = await getAdminUsers()
  users.value = response.data || []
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
    const tasks = [loadRules(), loadCalendars(), loadEscalationSettings(), loadUsers()]
    if (activeTab.value === 'logs') tasks.push(loadLogs())
    await Promise.all(tasks)
  } catch (error) {
    errorMessage.value = errorDetail(error, '时限规则加载失败。')
  } finally {
    loading.value = false
  }
}
async function saveEscalationDefaults() {
  savingDefaults.value = true
  try {
    const response = await updateReminderEscalationSettings(escalationDefaults.value)
    escalationDefaults.value = response.data
    message.success('升级默认值已保存')
  } catch (error) {
    errorMessage.value = errorDetail(error, '升级默认值保存失败')
  } finally {
    savingDefaults.value = false
  }
}
function openEditor(rule) {
  editingRule.value = normalizeRule({ ...rule })
  showEditor.value = true
}
function setEscalationEnabled(level, enabled) {
  if (!editingRule.value) return
  const enabledKey = `${level}_escalation_enabled`
  const delayKey = `${level}_escalation_delay_minutes`
  const defaultDelayKey = `${level}_delay_minutes`
  const wasEnabled = editingRule.value[enabledKey]
  editingRule.value[enabledKey] = enabled
  if (enabled && !wasEnabled) editingRule.value[delayKey] = escalationDefaults.value[defaultDelayKey]
}
async function saveRule() {
  saving.value = true
  try {
    if (editingRule.value.second_escalation_enabled && editingRule.value.second_recipient_mode === 'manual' && !editingRule.value.second_manual_recipient_user_ids.length) throw new Error('二级提醒至少选择一名提醒人')
    if (editingRule.value.third_escalation_enabled && editingRule.value.third_recipient_mode === 'manual' && !editingRule.value.third_manual_recipient_user_ids.length) throw new Error('三级提醒至少选择一名提醒人')
    const response = await updateSlaRule(editingRule.value.stage_code, {
      limit_minutes: editingRule.value.limit_minutes,
      calendar_mode: editingRule.value.calendar_mode,
      first_remind_minutes: editingRule.value.first_remind_minutes,
      overdue_repeat_minutes: editingRule.value.overdue_repeat_minutes,
      recipient_types: editingRule.value.recipient_types,
      calendar_id: editingRule.value.calendar_mode === 'working_day' ? editingRule.value.calendar_id : null,
      second_escalation_enabled: editingRule.value.second_escalation_enabled,
      second_escalation_delay_minutes: editingRule.value.second_escalation_delay_minutes,
      second_recipient_mode: editingRule.value.second_recipient_mode,
      second_manual_recipient_user_ids: editingRule.value.second_manual_recipient_user_ids,
      third_escalation_enabled: editingRule.value.third_escalation_enabled,
      third_escalation_delay_minutes: editingRule.value.third_escalation_delay_minutes,
      third_recipient_mode: editingRule.value.third_recipient_mode,
      third_manual_recipient_user_ids: editingRule.value.third_manual_recipient_user_ids,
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

watch(activeTab, tab => {
  router.replace({ query: { ...route.query, tab: tab === 'node' ? undefined : tab } })
  if (tab === 'logs') loadLogs()
})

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
.config-tabs { display: flex; gap: 6px; overflow-x: auto; border-bottom: 1px solid #dfe8f1; }
.config-tab { display: grid; gap: 4px; min-width: 136px; padding: 12px 14px; border: 0; border-bottom: 3px solid transparent; background: transparent; color: #70829a; text-align: left; cursor: pointer; }
.config-tab span { font-size: 14px; font-weight: 600; }
.config-tab small { font-size: 11px; }
.config-tab:hover, .config-tab.active { color: #0b8a61; }
.config-tab.active { border-bottom-color: #0b8a61; background: #f4fbf7; }
.content-card { border: 1px solid #dfe8f1; border-radius: 14px; background: #fff;  }
.escalation-defaults { display: grid; grid-template-columns: minmax(190px, .9fr) minmax(390px, 1.5fr) auto; align-items: center; gap: 22px; padding: 18px 22px; border-bottom: 1px solid #d9e9df; background: linear-gradient(100deg, #eff9f3, #fbfefd); }
.escalation-intro { display: grid; gap: 4px; }
.escalation-intro > span { color: #168657; font-size: 12px; font-weight: 600; letter-spacing: .04em; }
.escalation-intro strong { color: #25425c; font-size: 15px; }
.escalation-intro small { color: #70859a; font-size: 12px; line-height: 1.5; }
.escalation-values { display: flex; align-items: center; gap: 16px; min-width: 0; }
.escalation-value { display: flex; align-items: center; gap: 7px; color: #5f788e; font-size: 13px; white-space: nowrap; }
.escalation-value > span { color: #304c64; font-weight: 600; }
.escalation-value small { color: #72879a; font-size: 12px; }
.escalation-value em { color: #168657; font-size: 12px; font-style: normal; }
.escalation-values :deep(.n-input-number) { width: 86px; }
.escalation-separator { width: 1px; height: 32px; background: #cfe2d7; }
.escalation-action { display: flex; justify-content: flex-end; }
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
.rule-summary .escalation-status { padding: 2px 8px; border: 1px solid #d9e2eb; border-radius: 999px; background: #f7f9fb; color: #8290a4; font-size: 12px; }
.rule-summary .escalation-status.active { border-color: #b8dfca; background: #eef9f2; color: #168657; font-weight: 600; }
.log-card { overflow: hidden; }
.log-header { border-bottom: 1px solid #edf2f6; }
.log-card :deep(.n-data-table) { border-radius: 0 0 14px 14px; }
.log-card :deep(.n-data-table-th) { background: #f7f9fc; color: #70829a; font-weight: 600; }
.tab-content { display: grid; gap: 14px; }
@media (max-width: 980px) { .sla-rule-row { grid-template-columns: 1fr auto; } .rule-summary { grid-column: 1 / -1; grid-row: 2; } }
@media (max-width: 980px) { .escalation-defaults { grid-template-columns: minmax(190px, .8fr) 1fr; } .escalation-action { grid-column: 1 / -1; justify-content: flex-start; } }
@media (max-width: 680px) { .page-heading, .content-card-header { flex-direction: column; } .heading-actions, .node-search { width: 100%; } .heading-actions :deep(.n-button) { flex: 1; } .escalation-defaults { grid-template-columns: 1fr; gap: 14px; padding: 18px; } .escalation-values { display: grid; gap: 12px; } .escalation-separator { display: none; } .escalation-value { flex-wrap: wrap; } .escalation-value em { width: 100%; } .escalation-action, .escalation-action :deep(.n-button) { width: 100%; } .sla-rule-row { grid-template-columns: 1fr; } .rule-summary { grid-column: auto; grid-row: auto; } }
</style>

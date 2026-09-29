<template>
  <section class="calendar-admin-shell">
    <header v-if="view === 'calendar'" class="calendar-admin-header">
      <div>
        <span class="eyebrow">工作日历</span>
        <h2>{{ view === 'holiday' ? '节假日与批量调整' : '工作日历模板' }}</h2>
        <p>{{ view === 'holiday' ? '维护节假日、调休工作日和特殊班次，支持手工修改与表格文件导入。' : '维护单休、双休、大小周模板，供流程节点选择使用。' }}</p>
      </div>
      <n-button size="small" secondary :loading="loading" @click="runWithPreservedScroll(loadCalendars)">刷新日历</n-button>
    </header>

    <n-alert v-if="view === 'calendar'" type="info" :show-icon="false" class="calendar-hint">
      默认工作时间为 08:00-12:00、13:30-17:30，午休不计入时限；例外日期优先于日历模板生效。
    </n-alert>

    <div v-if="view === 'calendar'" class="calendar-toolbar calendar-selector">
      <label class="selector-label">当前日历</label>
      <n-select v-model:value="selectedId" :options="calendarOptions" class="calendar-select" @update:value="handleCalendarChange" />
      <n-button type="primary" @click="openCalendarEditor()">新建日历</n-button>
      <n-button :disabled="!selectedCalendar" @click="openCalendarEditor(selectedCalendar)">编辑日历</n-button>
    </div>

    <section v-if="selectedCalendar && view === 'calendar'" class="calendar-summary">
      <article class="calendar-summary-main">
        <span class="summary-label">当前生效模板</span>
        <strong>{{ selectedCalendar.name }}<em v-if="selectedCalendar.is_default">默认</em></strong>
        <small>{{ scheduleLabel(selectedCalendar.schedule_type) }} · 版本 {{ selectedCalendar.version || '未发布' }}</small>
      </article>
      <article>
        <span class="summary-label">工作时段</span>
        <strong>{{ periodSummary(selectedCalendar.weekly_periods) }}</strong>
        <small>午休不计时 · 中国上海时区</small>
      </article>
      <article>
        <span class="summary-label">节点规则</span>
        <strong>按节点配置</strong>
        <small>节点可单独选择工作日历</small>
      </article>
    </section>
    <div v-if="!selectedCalendar && view === 'calendar'" class="empty-state">暂无工作日历，请先新建一个日历模板。</div>

    <template v-if="view === 'calendar'">
      <section class="calendar-panel">
        <div class="panel-header">
          <div><span class="eyebrow">日历模板</span><h3>工作时间与班制</h3></div>
          <span class="panel-hint">工作日历保存后立即用于新的时限计算</span>
        </div>
        <div v-if="selectedCalendar" class="calendar-detail-grid">
          <div><span>日历类型</span><strong>{{ scheduleLabel(selectedCalendar.schedule_type) }}</strong></div>
          <div><span>时区</span><strong>{{ timezoneLabel(selectedCalendar.timezone) }}</strong></div>
          <div><span>工作日</span><strong>{{ workdaySummary(selectedCalendar.schedule_type) }}</strong></div>
          <div v-if="selectedCalendar.schedule_type === 'big_small_week'"><span>大小周起始</span><strong>{{ selectedCalendar.anchor_date || '未配置' }} / {{ selectedCalendar.anchor_is_big_week ? '大周' : '小周' }}</strong></div>
        </div>
      </section>
    </template>

    <section v-else class="calendar-panel exception-panel">
      <div class="panel-header">
        <div><span class="eyebrow">例外日期</span><h3>节假日、调休与特殊班次</h3></div>
        <div class="calendar-toolbar panel-actions">
          <n-button size="small" type="primary" :disabled="!selectedCalendar" @click="openExceptionEditor()">新增日期</n-button>
          <label class="import-button"><input type="file" accept=".csv,.xlsx" @change="importFile" />导入表格文件</label>
        </div>
      </div>
      <n-data-table :columns="exceptionColumns" :data="exceptions" :loading="exceptionsLoading" :pagination="{ pageSize: 12 }" />
    </section>

    <n-modal v-model:show="calendarEditorVisible" preset="card" :title="calendarEditing ? '编辑工作日历' : '新建工作日历'" style="width: min(680px, calc(100vw - 32px))">
      <n-form label-placement="top">
        <n-grid :cols="2" :x-gap="16" responsive="screen" item-responsive>
          <n-form-item-gi label="名称"><n-input v-model:value="calendarForm.name" /></n-form-item-gi>
          <n-form-item-gi label="模式"><n-select v-model:value="calendarForm.schedule_type" :options="scheduleOptions" /></n-form-item-gi>
          <n-form-item-gi label="默认日历"><n-switch v-model:value="calendarForm.is_default" /></n-form-item-gi>
          <n-form-item-gi v-if="calendarForm.schedule_type === 'big_small_week'" label="轮换起始日期"><n-date-picker v-model:value="anchorTimestamp" type="date" /></n-form-item-gi>
          <n-form-item-gi v-if="calendarForm.schedule_type === 'big_small_week'" label="起始周"><n-select v-model:value="calendarForm.anchor_is_big_week" :options="[{ label: '大周', value: true }, { label: '小周', value: false }]" /></n-form-item-gi>
        </n-grid>
        <n-grid :cols="4" :x-gap="10" responsive="screen" item-responsive>
          <n-form-item-gi label="上午开始"><n-input v-model:value="hours.morningStart" /></n-form-item-gi>
          <n-form-item-gi label="上午结束"><n-input v-model:value="hours.morningEnd" /></n-form-item-gi>
          <n-form-item-gi label="下午开始"><n-input v-model:value="hours.afternoonStart" /></n-form-item-gi>
          <n-form-item-gi label="下午结束"><n-input v-model:value="hours.afternoonEnd" /></n-form-item-gi>
        </n-grid>
        <n-form-item label="每日工作时段"><n-text depth="3">统一默认 08:00-12:00、13:30-17:30；后续可按星期调整。</n-text></n-form-item>
      </n-form>
      <template #footer><n-space justify="end"><n-button @click="calendarEditorVisible = false">取消</n-button><n-button type="primary" :loading="saving" @click="saveCalendar">保存</n-button></n-space></template>
    </n-modal>
    <n-modal v-model:show="exceptionEditorVisible" preset="card" :title="exceptionEditing ? '编辑例外日期' : '新增例外日期'" style="width: min(520px, calc(100vw - 32px))">
      <n-form label-placement="top">
         <n-grid :cols="2" :x-gap="12" responsive="screen" item-responsive>
           <n-form-item-gi label="开始日期"><n-date-picker v-model:value="exceptionStartDate" type="date" clearable /></n-form-item-gi>
           <n-form-item-gi label="结束日期"><n-date-picker v-model:value="exceptionEndDate" type="date" clearable /></n-form-item-gi>
         </n-grid>
         <n-form-item label="类型"><n-select v-model:value="exceptionForm.exception_type" :options="exceptionTypeOptions" /></n-form-item>
         <n-form-item label="全天"><n-switch v-model:value="exceptionForm.all_day" /></n-form-item>
         <n-grid v-if="!exceptionForm.all_day" :cols="2" :x-gap="12" responsive="screen" item-responsive>
           <n-form-item-gi label="开始时间"><input v-model="exceptionForm.start_time" class="time-input" type="time" /></n-form-item-gi>
           <n-form-item-gi label="结束时间"><input v-model="exceptionForm.end_time" class="time-input" type="time" /></n-form-item-gi>
         </n-grid>
         <n-form-item label="说明"><n-input v-model:value="exceptionForm.description" /></n-form-item>
      </n-form>
      <template #footer><n-space justify="end"><n-button @click="exceptionEditorVisible = false">取消</n-button><n-button type="primary" :loading="saving" @click="saveException">保存</n-button></n-space></template>
    </n-modal>
  </section>
</template>

<script setup>
import { computed, h, onMounted, ref, watch } from 'vue'
import { NAlert, NButton, NDataTable, NDatePicker, NForm, NFormItem, NFormItemGi, NGrid, NInput, NModal, NSpace, NSelect, NSwitch, NText, useDialog, useMessage } from 'naive-ui'
import { batchCalendarExceptions, createWorkCalendar, deleteCalendarException, getCalendarExceptions, getWorkCalendars, importCalendarExceptions, updateCalendarException, updateWorkCalendar } from '../api/config'
import { runWithPreservedScroll } from '../utils/scroll-position'

const props = defineProps({ view: { type: String, default: 'calendar' } })
const message = useMessage()
const dialog = useDialog()
const loading = ref(false)
const saving = ref(false)
const exceptionsLoading = ref(false)
const calendars = ref([])
const exceptions = ref([])
const selectedId = ref(null)
const calendarOptions = computed(() => calendars.value.map(item => ({ label: item.is_default ? item.name + '\uFF08\u9ED8\u8BA4\uFF09' : item.name, value: item.id })))
const calendarEditorVisible = ref(false)
const exceptionEditorVisible = ref(false)
const removingExceptionId = ref(null)
const calendarEditing = ref(null)
const exceptionEditing = ref(null)
const anchorTimestamp = ref(null)
const exceptionStartDate = ref(null)
const exceptionEndDate = ref(null)
const calendarForm = ref(defaultCalendar())
const hours = ref({ morningStart: '08:00', morningEnd: '12:00', afternoonStart: '13:30', afternoonEnd: '17:30' })
const exceptionForm = ref(defaultException())

const scheduleOptions = [{ label: '双休', value: 'double_rest' }, { label: '单休', value: 'single_rest' }, { label: '大小周', value: 'big_small_week' }]
const exceptionTypeOptions = [{ label: '节假日/休息日', value: 'holiday' }, { label: '调休工作日', value: 'makeup_workday' }, { label: '特殊工作时段', value: 'special_schedule' }]
const selectedCalendar = computed(() => calendars.value.find(item => item.id === selectedId.value))
const exceptionColumns = [
  { title: '创建时间', key: 'created_at', width: 160, render: row => formatDateTime(row.created_at) },
  { title: '类型', key: 'exception_type', width: 180, render: row => exceptionTypeOptions.find(item => item.value === row.exception_type)?.label || row.exception_type },
  { title: '开始日期', key: 'start_date', width: 150, render: row => formatDate(row.range_start_date || row.exception_date) },
  { title: '结束日期', key: 'end_date', width: 150, render: row => formatDate(row.range_end_date || row.exception_date) },
  { title: '时间', key: 'time', width: 150, render: row => row.periods?.[0] ? `${row.periods[0].start}-${row.periods[0].end}` : '全天' },
  { title: '来源', key: 'source', width: 100, render: row => row.source === 'import' ? '导入' : '手工' },
  { title: '说明', key: 'description', width: 180 },
  { title: '操作', key: 'actions', width: 150, align: 'center', render: row => h(NSpace, { size: 6 }, { default: () => [
    h(NButton, { size: 'small', onClick: () => openExceptionEditor(row) }, { default: () => '编辑' }),
    h(NButton, { size: 'small', type: 'error', secondary: true, loading: removingExceptionId.value === row.id, onClick: () => confirmRemoveException(row) }, { default: () => '移除' }),
  ] }) },
]

function createCalendarCode() { return `calendar_${Date.now()}` }
function defaultCalendar() { return { code: createCalendarCode(), name: '', schedule_type: 'double_rest', timezone: 'Asia/Shanghai', weekly_periods: {}, is_default: false, is_active: true, anchor_date: null, anchor_is_big_week: null } }
function defaultException() { return { exception_date: '', exception_type: 'holiday', periods: [], all_day: true, start_time: '08:00', end_time: '17:30', description: '', is_active: true } }
function makeWeeklyPeriods() { const lastDay = calendarForm.value.schedule_type === 'double_rest' ? 4 : 5; const values = [{ start: hours.value.morningStart, end: hours.value.morningEnd }, { start: hours.value.afternoonStart, end: hours.value.afternoonEnd }]; return Object.fromEntries(Array.from({ length: lastDay + 1 }, (_, day) => [day, values])) }
function syncHours(row) { const first = Object.values(row?.weekly_periods || {})[0]?.[0]; const second = Object.values(row?.weekly_periods || {})[0]?.[1]; hours.value = { morningStart: first?.start || '08:00', morningEnd: first?.end || '12:00', afternoonStart: second?.start || '13:30', afternoonEnd: second?.end || '17:30' } }
function scheduleLabel(value) { return scheduleOptions.find(item => item.value === value)?.label || value }
function timezoneLabel(value) { return value === 'Asia/Shanghai' ? '中国上海时区' : value || '未配置' }
function workdaySummary(value) { return value === 'double_rest' ? '周一至周五' : value === 'single_rest' ? '周一至周六' : '按大小周轮换' }
function periodSummary(periods) { return Object.values(periods || {}).flat().map(item => `${item.start}-${item.end}`).filter((value, index, all) => all.indexOf(value) === index).join('、') || '未配置' }
function formatDate(value) { return value ? String(value).slice(0, 10) : '-' }
function formatDateTime(value) {
  if (!value) return '-'
  const source = String(value)
  const normalized = /(?:Z|[+-]\d{2}:?\d{2})$/.test(source) ? source : `${source}Z`
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return source.replace('T', ' ').slice(0, 16)
  return new Intl.DateTimeFormat('zh-CN', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false }).format(date).replaceAll('/', '-')
}
function toDate(value) {
  if (!value) return null
  const date = new Date(value)
  const pad = part => String(part).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}
function toDateRange(values) {
  if (!values?.[0] || !values?.[1]) return []
  const start = new Date(values[0])
  const end = new Date(values[1])
  start.setHours(0, 0, 0, 0)
  end.setHours(0, 0, 0, 0)
  const dates = []
  for (const cursor = new Date(start); cursor <= end; cursor.setDate(cursor.getDate() + 1)) dates.push(toDate(cursor))
  return dates
}
function errorDetail(error, fallback) { return error.response?.data?.detail || fallback }
async function loadCalendars() {
  loading.value = true
  try {
    calendars.value = (await getWorkCalendars()).data || []
    if (!selectedId.value || !calendars.value.some(item => item.id === selectedId.value)) selectedId.value = calendars.value[0]?.id || null
    if (props.view === 'holiday') await loadExceptions()
  } catch (error) {
    message.error(errorDetail(error, '工作日历加载失败'))
  } finally {
    loading.value = false
  }
}
async function loadExceptions() {
  if (!selectedId.value) return
  exceptionsLoading.value = true
  try { exceptions.value = (await getCalendarExceptions(selectedId.value)).data || [] } catch (error) { message.error(errorDetail(error, '例外日期加载失败')) } finally { exceptionsLoading.value = false }
}
async function handleCalendarChange() { if (props.view === 'holiday') await loadExceptions() }
function openCalendarEditor(row = null) { calendarEditing.value = row; calendarForm.value = row ? { ...row } : defaultCalendar(); syncHours(row); anchorTimestamp.value = row?.anchor_date ? new Date(row.anchor_date).getTime() : null; calendarEditorVisible.value = true }
async function saveCalendar() {
  saving.value = true
  try {
    const body = { ...calendarForm.value, anchor_date: toDate(anchorTimestamp.value), weekly_periods: makeWeeklyPeriods() }
    const response = calendarEditing.value ? await updateWorkCalendar(calendarEditing.value.id, body) : await createWorkCalendar(body)
    const row = response.data
    calendars.value = calendarEditing.value ? calendars.value.map(item => item.id === row.id ? row : item) : [...calendars.value, row]
    selectedId.value = row.id; calendarEditorVisible.value = false
    if (props.view === 'holiday') await loadExceptions()
    message.success('工作日历已保存')
  } catch (error) { message.error(errorDetail(error, '工作日历保存失败')) } finally { saving.value = false }
}
function openExceptionEditor(row = null) {
  exceptionEditing.value = row
  const period = row?.periods?.[0]
  exceptionForm.value = row ? { ...row, all_day: !period, start_time: period?.start || '08:00', end_time: period?.end || '17:30' } : defaultException()
  const startDate = row?.range_start_date || row?.exception_date
  const endDate = row?.range_end_date || row?.exception_date
  exceptionStartDate.value = startDate ? new Date(startDate).getTime() : Date.now()
  exceptionEndDate.value = endDate ? new Date(endDate).getTime() : Date.now()
  exceptionEditorVisible.value = true
}
async function saveException() {
  saving.value = true
  try {
    const { start_time, end_time, all_day, ...form } = exceptionForm.value
    const periods = all_day ? [] : [{ start: start_time, end: end_time }]
    const exceptionDates = toDateRange([exceptionStartDate.value, exceptionEndDate.value])
    if (!exceptionDates.length) throw new Error('请选择开始日期和结束日期')
    if (exceptionEditing.value) {
      await updateCalendarException(selectedId.value, exceptionEditing.value.id, { ...form, start_date: exceptionDates[0], end_date: exceptionDates[exceptionDates.length - 1], periods })
    } else {
      await batchCalendarExceptions(selectedId.value, { ...form, exception_dates: exceptionDates, periods })
    }
    exceptionEditorVisible.value = false; await loadExceptions(); message.success('例外日期已保存')
  } catch (error) { message.error(errorDetail(error, '例外日期保存失败')) } finally { saving.value = false }
}
function confirmRemoveException(row) {
  dialog.warning({
    title: '确认移除',
    content: '移除后当前日期将恢复按工作日历计算，是否继续？',
    positiveText: '确认移除',
    negativeText: '取消',
    onPositiveClick: () => removeException(row),
  })
}
async function removeException(row) {
  if (removingExceptionId.value) return
  removingExceptionId.value = row.id
  try {
    await deleteCalendarException(selectedId.value, row.id)
    await loadExceptions()
    message.success('节假日/调休班次已移除')
  } catch (error) {
    message.error(errorDetail(error, '节假日/调休班次移除失败'))
  } finally {
    removingExceptionId.value = null
  }
}
async function importFile(event) { const file = event.target.files?.[0]; if (!file) return; try { const result = (await importCalendarExceptions(selectedId.value, file)).data; if (result.errors?.length) message.warning(`导入 ${result.imported} 条，${result.errors.length} 条失败`); else message.success(`成功导入 ${result.imported} 条`); await loadExceptions() } catch (error) { message.error(errorDetail(error, '文件导入失败')) } finally { event.target.value = '' } }
watch(() => props.view, async value => { if (value === 'holiday' && selectedId.value) await loadExceptions() })
onMounted(loadCalendars)
</script>

<style scoped>
.calendar-admin-shell { display: grid; gap: 14px; padding: 22px; border: 1px solid #dfe8f1; border-radius: 14px; background: #fff; box-shadow: 0 10px 28px rgba(36, 61, 88, .06); color: #172b45; }
.calendar-admin-header, .panel-header { display: flex; align-items: flex-start; justify-content: space-between; gap: 18px; }
.calendar-admin-header h2, .panel-header h3 { margin: 5px 0 0; color: #172b45; }
.calendar-admin-header h2 { font-size: 20px; }
.calendar-admin-header p { margin: 8px 0 0; color: #6d8098; font-size: 13px; line-height: 1.6; }
.eyebrow, .summary-label, .calendar-detail-grid span { display: block; color: #6d8098; font-size: 12px; }
.calendar-hint { border: 1px solid #d8e7f3; background: #f4f8fc; color: #48627f; }
.calendar-toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: 10px; }
.calendar-selector { padding: 12px; border: 1px solid #e4ebf2; border-radius: 10px; background: #f8fafc; }
.selector-label { color: #6d8098; font-size: 13px; }
.calendar-select { width: min(340px, 100%); }
.calendar-summary { display: grid; grid-template-columns: 1.3fr 1fr 1fr; gap: 12px; }
.calendar-summary article { display: grid; gap: 7px; min-height: 100px; padding: 16px; border-radius: 10px; background: #f4f8fc; }
.calendar-summary strong { color: #173a63; font-size: 18px; }
.calendar-summary small { color: #71849b; font-size: 12px; }
.calendar-summary em { margin-left: 7px; padding: 3px 7px; border-radius: 999px; background: #e5f7ef; color: #0b8a61; font-size: 11px; font-style: normal; vertical-align: 2px; }
.calendar-panel { overflow: hidden; border: 1px solid #e4ebf2; border-radius: 10px; }
.panel-header { padding: 18px; border-bottom: 1px solid #edf2f6; }
.panel-hint { color: #8290a4; font-size: 12px; }
.calendar-detail-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; padding: 18px; }
.calendar-detail-grid div { display: grid; gap: 7px; padding: 12px; border-radius: 8px; background: #f8fafc; }
.calendar-detail-grid strong { color: #314d6d; font-size: 13px; }
.exception-panel :deep(.n-data-table), .calendar-panel :deep(.n-data-table) { border-radius: 0; }
.panel-actions { justify-content: flex-end; }
.import-button { padding: 6px 11px; border: 1px solid #d8e0ea; border-radius: 6px; color: #315b8f; cursor: pointer; font-size: 13px; }
.import-button input { display: none; }
.time-input { box-sizing: border-box; width: 100%; min-height: 34px; padding: 0 10px; border: 1px solid #d8e0ea; border-radius: 6px; color: #172b45; font: inherit; }
.empty-state { display: grid; place-items: center; gap: 7px; min-height: 120px; padding: 20px; border: 1px dashed #cbd9e6; border-radius: 10px; color: #7a8da4; font-size: 13px; text-align: center; }
.empty-state strong { color: #415b78; }
.empty-state.compact { border: 0; border-radius: 0; }
@media (max-width: 860px) { .calendar-summary { grid-template-columns: 1fr 1fr; } .calendar-summary-main { grid-column: 1 / -1; } .calendar-detail-grid { grid-template-columns: 1fr 1fr; } }
@media (max-width: 600px) { .calendar-admin-shell { padding: 14px; } .calendar-admin-header, .panel-header { flex-direction: column; } .calendar-summary, .calendar-detail-grid { grid-template-columns: 1fr; } .calendar-summary-main { grid-column: auto; } .calendar-select { width: 100%; } .panel-actions { justify-content: flex-start; } }
</style>

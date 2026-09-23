<template>
  <n-card title="工作日历与例外日期" :bordered="false" class="calendar-card">
    <template #header-extra>
      <n-button size="small" :loading="loading" @click="loadCalendars">刷新</n-button>
    </template>
    <n-alert type="info" :show-icon="false" class="calendar-hint">
      默认工作时间为 08:00–12:00、13:00–18:00，午休不计入时限。管理员可维护单休、双休、大小周及节假日调休。
    </n-alert>
    <n-collapse v-model:expanded-names="expanded" accordion>
      <n-collapse-item name="calendar" title="日历模板与部门适用范围">
        <div class="calendar-toolbar">
          <n-select v-model:value="selectedId" :options="calendarOptions" style="min-width: 240px" @update:value="loadExceptions" />
          <n-button type="primary" @click="openCalendarEditor()">新建日历</n-button>
          <n-button :disabled="!selectedCalendar" @click="openCalendarEditor(selectedCalendar)">编辑日历</n-button>
        </div>
        <n-descriptions v-if="selectedCalendar" bordered :column="2" size="small">
          <n-descriptions-item label="日历类型">{{ scheduleLabel(selectedCalendar.schedule_type) }}</n-descriptions-item>
          <n-descriptions-item label="版本">{{ selectedCalendar.version }}</n-descriptions-item>
          <n-descriptions-item label="工作时间" :span="2">{{ periodSummary(selectedCalendar.weekly_periods) }}</n-descriptions-item>
          <n-descriptions-item v-if="selectedCalendar.schedule_type === 'big_small_week'" label="大小周起始">
            {{ selectedCalendar.anchor_date || '未配置' }} / {{ selectedCalendar.anchor_is_big_week ? '大周' : '小周' }}
          </n-descriptions-item>
        </n-descriptions>
      </n-collapse-item>
      <n-collapse-item name="exceptions" title="节假日、调休与特殊班次">
        <div class="calendar-toolbar">
          <n-button type="primary" :disabled="!selectedCalendar" @click="openExceptionEditor()">新增日期</n-button>
          <n-button :disabled="!selectedCalendar" @click="applyBatch">批量设置日期</n-button>
          <label class="import-button"><input type="file" accept=".csv,.xlsx" @change="importFile" />导入 CSV/XLSX</label>
        </div>
      <n-collapse-item name="departments" title="部门日历归属">
        <div class="calendar-toolbar"><n-button type="primary" @click="createDepartmentByPrompt">新增部门</n-button></div>
        <n-data-table :columns="departmentColumns" :data="departments" :pagination="false" />
      </n-collapse-item>
        <n-data-table :columns="exceptionColumns" :data="exceptions" :loading="exceptionsLoading" :pagination="{ pageSize: 12 }" />
      </n-collapse-item>
    </n-collapse>

    <n-modal v-model:show="calendarEditorVisible" preset="card" :title="calendarEditing ? '编辑工作日历' : '新建工作日历'" style="width: min(680px, calc(100vw - 32px))">
      <n-form label-placement="top">
        <n-grid :cols="2" :x-gap="16" responsive="screen" item-responsive>
          <n-form-item-gi label="编码"><n-input v-model:value="calendarForm.code" :disabled="!!calendarEditing" /></n-form-item-gi>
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
        <n-form-item label="每日工作时段"><n-text depth="3">统一默认 08:00–12:00、13:00–18:00；后续可按星期调整。</n-text></n-form-item>
      </n-form>
      <template #footer><n-space justify="end"><n-button @click="calendarEditorVisible = false">取消</n-button><n-button type="primary" :loading="saving" @click="saveCalendar">保存</n-button></n-space></template>
    </n-modal>

    <n-modal v-model:show="exceptionEditorVisible" preset="card" :title="exceptionEditing ? '编辑例外日期' : '新增例外日期'" style="width: min(520px, calc(100vw - 32px))">
      <n-form label-placement="top">
        <n-form-item label="日期"><n-date-picker v-model:value="exceptionTimestamp" type="date" /></n-form-item>
        <n-form-item label="类型"><n-select v-model:value="exceptionForm.exception_type" :options="exceptionTypeOptions" /></n-form-item>
        <n-form-item label="说明"><n-input v-model:value="exceptionForm.description" /></n-form-item>
      </n-form>
      <template #footer><n-space justify="end"><n-button @click="exceptionEditorVisible = false">取消</n-button><n-button type="primary" :loading="saving" @click="saveException">保存</n-button></n-space></template>
    </n-modal>
  </n-card>
</template>

<script setup>
import { computed, h, onMounted, ref } from 'vue'
import { NAlert, NButton, NCard, NCollapse, NCollapseItem, NDataTable, NDatePicker, NDescriptions, NDescriptionsItem, NForm, NFormItem, NFormItemGi, NGrid, NInput, NModal, NSpace, NSelect, NSwitch, NText, useMessage } from 'naive-ui'
import { batchCalendarExceptions, createCalendarException, createDepartment, createWorkCalendar, getCalendarExceptions, getDepartments, getWorkCalendars, importCalendarExceptions, updateCalendarException, updateWorkCalendar } from '../api/config'

const message = useMessage()
const loading = ref(false)
const saving = ref(false)
const exceptionsLoading = ref(false)
const expanded = ref([])
const calendars = ref([])
const exceptions = ref([])
const selectedId = ref(null)
const calendarEditorVisible = ref(false)
const exceptionEditorVisible = ref(false)
const calendarEditing = ref(null)
const exceptionEditing = ref(null)
const departments = ref([])
const departmentColumns = [{ title: '部门', key: 'name' }, { title: '编码', key: 'code' }, { title: '默认日历', key: 'default_calendar_id', render: row => calendars.value.find(item => item.id === row.default_calendar_id)?.name || '未指定' }]
const anchorTimestamp = ref(null)
const exceptionTimestamp = ref(null)
const calendarForm = ref(defaultCalendar())
const hours = ref({ morningStart: '08:00', morningEnd: '12:00', afternoonStart: '13:00', afternoonEnd: '18:00' })
const exceptionForm = ref(defaultException())

const scheduleOptions = [{ label: '双休', value: 'double_rest' }, { label: '单休', value: 'single_rest' }, { label: '大小周', value: 'big_small_week' }]
const exceptionTypeOptions = [{ label: '节假日/休息日', value: 'holiday' }, { label: '调休工作日', value: 'makeup_workday' }, { label: '特殊工作时段', value: 'special_schedule' }]
const calendarOptions = computed(() => calendars.value.map(item => ({ label: `${item.name}${item.is_default ? '（默认）' : ''}`, value: item.id })))
const selectedCalendar = computed(() => calendars.value.find(item => item.id === selectedId.value))
const exceptionColumns = [
  { title: '日期', key: 'exception_date' },
  { title: '类型', key: 'exception_type', render: row => exceptionTypeOptions.find(item => item.value === row.exception_type)?.label || row.exception_type },
  { title: '来源', key: 'source', render: row => row.source === 'import' ? '导入' : '手工' },
  { title: '说明', key: 'description' },
  { title: '操作', key: 'actions', width: 90, render: row => h(NButton, { size: 'small', onClick: () => openExceptionEditor(row) }, { default: () => '编辑' }) },
]

function defaultCalendar() { return { code: '', name: '', schedule_type: 'double_rest', timezone: 'Asia/Shanghai', weekly_periods: {}, is_default: false, is_active: true, anchor_date: null, anchor_is_big_week: null } }
function defaultException() { return { exception_date: '', exception_type: 'holiday', periods: [], description: '', is_active: true } }
function makeWeeklyPeriods() { const lastDay = calendarForm.value.schedule_type === 'double_rest' ? 4 : 5; const values = [{ start: hours.value.morningStart, end: hours.value.morningEnd }, { start: hours.value.afternoonStart, end: hours.value.afternoonEnd }]; return Object.fromEntries(Array.from({ length: lastDay + 1 }, (_, day) => [day, values])) }
function syncHours(row) { const first = Object.values(row?.weekly_periods || {})[0]?.[0]; const second = Object.values(row?.weekly_periods || {})[0]?.[1]; hours.value = { morningStart: first?.start || '08:00', morningEnd: first?.end || '12:00', afternoonStart: second?.start || '13:00', afternoonEnd: second?.end || '18:00' } }
function scheduleLabel(value) { return scheduleOptions.find(item => item.value === value)?.label || value }
function periodSummary(periods) { return Object.values(periods || {}).flat().map(item => `${item.start}-${item.end}`).filter((value, index, all) => all.indexOf(value) === index).join('、') || '未配置' }
function toDate(value) { return value ? new Date(value).toISOString().slice(0, 10) : null }
function errorDetail(error, fallback) { return error.response?.data?.detail || fallback }
async function loadCalendars() {
  loading.value = true
  try { calendars.value = (await getWorkCalendars()).data || []; if (!selectedId.value && calendars.value.length) selectedId.value = calendars.value[0].id; await loadExceptions() } catch (error) { message.error(errorDetail(error, '工作日历加载失败')) } finally { loading.value = false }
  try { departments.value = (await getDepartments()).data || [] } catch (error) { message.error(errorDetail(error, '部门加载失败')) }
}
async function loadExceptions() {
  if (!selectedId.value) return
  exceptionsLoading.value = true
  try { exceptions.value = (await getCalendarExceptions(selectedId.value)).data || [] } catch (error) { message.error(errorDetail(error, '例外日期加载失败')) } finally { exceptionsLoading.value = false }
}
function openCalendarEditor(row = null) { calendarEditing.value = row; calendarForm.value = row ? { ...row } : defaultCalendar(); syncHours(row); anchorTimestamp.value = row?.anchor_date ? new Date(row.anchor_date).getTime() : null; calendarEditorVisible.value = true }
async function saveCalendar() {
  saving.value = true
  try {
    const body = { ...calendarForm.value, anchor_date: toDate(anchorTimestamp.value), weekly_periods: makeWeeklyPeriods() }
    const response = calendarEditing.value ? await updateWorkCalendar(calendarEditing.value.id, body) : await createWorkCalendar(body)
    const row = response.data
    calendars.value = calendarEditing.value ? calendars.value.map(item => item.id === row.id ? row : item) : [...calendars.value, row]
    selectedId.value = row.id; calendarEditorVisible.value = false; await loadExceptions(); message.success('工作日历已保存')
  } catch (error) { message.error(errorDetail(error, '工作日历保存失败')) } finally { saving.value = false }
}
function openExceptionEditor(row = null) { exceptionEditing.value = row; exceptionForm.value = row ? { ...row } : defaultException(); exceptionTimestamp.value = row?.exception_date ? new Date(row.exception_date).getTime() : Date.now(); exceptionEditorVisible.value = true }
async function saveException() {
  saving.value = true
  try {
    const body = { ...exceptionForm.value, exception_date: toDate(exceptionTimestamp.value) }
    if (exceptionEditing.value) await updateCalendarException(selectedId.value, exceptionEditing.value.id, body); else await createCalendarException(selectedId.value, body)
    exceptionEditorVisible.value = false; await loadExceptions(); message.success('例外日期已保存')
  } catch (error) { message.error(errorDetail(error, '例外日期保存失败')) } finally { saving.value = false }
}
async function applyBatch() {
  const raw = window.prompt('请输入日期，多个日期用逗号分隔，例如 2026-10-01,2026-10-02')
  if (!raw) return
  const type = window.prompt('请输入类型：holiday（节假日）、makeup_workday（调休工作日）或 special_schedule（特殊班次）', 'holiday') || 'holiday'
  try { await batchCalendarExceptions(selectedId.value, { exception_dates: raw.split(/[,，\s]+/).filter(Boolean), exception_type: type, periods: [], description: '批量维护' }); await loadExceptions(); message.success('批量日期已保存') } catch (error) { message.error(errorDetail(error, '批量保存失败')) }
}
async function importFile(event) { const file = event.target.files?.[0]; if (!file) return; try { const result = (await importCalendarExceptions(selectedId.value, file)).data; if (result.errors?.length) message.warning(`导入 ${result.imported} 条，${result.errors.length} 条失败`); else message.success(`成功导入 ${result.imported} 条`); await loadExceptions() } catch (error) { message.error(errorDetail(error, '文件导入失败')) } finally { event.target.value = '' } }
onMounted(loadCalendars)
async function createDepartmentByPrompt() {
  const code = window.prompt('请输入部门编码')
  const name = code && window.prompt('请输入部门名称')
  if (!code || !name) return
  try { await createDepartment({ code, name, default_calendar_id: selectedId.value, is_active: true }); departments.value = (await getDepartments()).data || []; message.success('部门已保存') } catch (error) { message.error(errorDetail(error, '部门保存失败')) }
}
</script>

<style scoped>
.calendar-card { border: 1px solid #e3eaf2; border-radius: 14px; box-shadow: 0 10px 28px rgba(36, 61, 88, .06); }
.calendar-hint { margin-bottom: 14px; }
.calendar-toolbar { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 14px; align-items: center; }
.import-button { border: 1px solid #d8e0ea; border-radius: 4px; padding: 5px 12px; color: #315b8f; cursor: pointer; font-size: 14px; }
.import-button input { display: none; }
</style>

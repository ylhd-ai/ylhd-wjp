<template>
  <section class="workflow-config-page">
    <header class="page-heading">
      <div>
        <h1>流程配置</h1>
        <p>配置人工节点处理人、完成规则、受控跳转范围和 ERP 定时同步。</p>
      </div>
      <n-button type="primary" @click="showSaveGuidance">保存配置</n-button>
    </header>

    <section class="top-config-grid">
      <n-card class="pmc-config-card" :bordered="false">
        <template #header>
          <div class="card-title-row">
            <span>PMC 阶段节点配置</span>
            <n-tag type="tertiary" size="small">人工节点</n-tag>
          </div>
        </template>
        <div class="pmc-stage-list">
          <div v-for="stage in pmcStageAssignees" :key="stage.stage_code" class="pmc-stage-row">
            <strong>{{ stage.stage_name }}</strong>
            <n-select v-model:value="stage.user_ids" :options="userOptions" multiple filterable size="small" placeholder="选择处理人" />
            <n-select :value="pmcCompletionRule(stage.stage_code)" :options="completionRuleOptions" size="small" disabled />
            <n-button size="small" @click="savePmcStage(stage)">保存</n-button>
          </div>
        </div>
        <div class="skip-warning">
          <strong>特殊跳转：</strong>“此订单无需运算”允许跳转至“审批下推计划订单完成”或“物料齐套确认”，操作时必须填写原因。
        </div>
      </n-card>

      <div class="sync-column">
        <n-card class="erp-sync-card" :bordered="false">
          <template #header>
            <div class="card-title-row">
              <span>ERP 定时同步</span>
              <n-tag type="info" size="small">演示配置</n-tag>
            </div>
          </template>
          <div class="sync-status"><span></span>ERP 接口未接入 · 展示占位</div>
          <p class="sync-time">上次成功：{{ erpSyncState.lastSuccess }}<br />下次执行：{{ erpSyncState.nextRun }}</p>
          <div class="sync-setting-row">
            <strong>同步间隔</strong>
            <n-select v-model:value="erpSyncState.interval" :options="syncIntervalOptions" size="small" @update:value="notifyPlaceholder" />
          </div>
          <div class="sync-setting-row">
            <strong>执行时间段</strong>
            <n-input v-model:value="erpSyncState.window" size="small" @update:value="notifyPlaceholder" />
          </div>
          <n-button type="primary" size="small" @click="requestPlaceholderSync">立即同步</n-button>
        </n-card>

        <n-card class="sync-results-card" :bordered="false">
          <template #header>
            <div class="card-title-row">
              <span>最近同步结果</span>
              <a href="#sync-results" @click.prevent="showSyncLogPlaceholder">查看日志</a>
            </div>
          </template>
          <div v-for="result in syncResults" :key="result.time + result.title" class="sync-result-row">
            <span :class="['result-dot', result.tone]"></span>
            <div><strong>{{ result.title }}</strong><small>{{ result.time }} · {{ result.status }}</small></div>
          </div>
        </n-card>
      </div>
    </section>

    <section class="lower-config-grid">
      <n-card title="全部资料节点处理人" class="config-section-card" :bordered="false">
        <n-alert type="info" :show-icon="false" style="margin-bottom:12px">
          当前资料节点的处理人可上传、在线编辑并完成流转；原上传人可删除自己的附件。
        </n-alert>
        <div class="stage-assignee-list">
          <div v-for="stage in stageAssignees" :key="stage.stage_code" class="stage-assignee-row">
            <n-text>{{ stage.stage_name }}</n-text>
            <n-select v-model:value="stage.user_ids" :options="userOptions" multiple filterable />
            <n-button type="primary" size="small" @click="saveStageAssignees(stage)">保存</n-button>
          </div>
        </div>
      </n-card>
      <NodeTransitionsEditor :nodes="nodes" :transitions="transitions" @save="saveTransitions" />
      <n-card title="当前规则总览（矩阵视图）" class="config-section-card" :bordered="false">
        <n-data-table :columns="matrixCols" :data="matrixData" :bordered="true" size="small" :pagination="false" />
      </n-card>
    </section>
  </section>
</template>

<script setup>
import { ref, computed, onMounted, reactive } from 'vue'
import {
  NCard, NDataTable, NButton, NSelect, NInput, NTag, NText, NAlert, useMessage,
} from 'naive-ui'
import NodeTransitionsEditor from '../components/NodeTransitionsEditor.vue'
import {
  getTransitions, addTransition, deleteTransition, getStageAssignees, updateStageAssignees,
} from '../api/config'
import api from '../api/index'

const message = useMessage()
const nodeLabels = { 1: '客户下单', 2: '下ERP订单', 3: '订单评审', 4: '采购订单申请', 5: '出货申请', 6: '出货财务复核' }
const nodes = [1, 2, 3, 4, 5, 6].map(i => ({ id: i, label: nodeLabels[i] }))
const stageAssignees = ref([])

const pmcStageCodes = ['plan_order_approved', 'material_kitting_confirmed', 'pmc_production_plan_released']
const pmcCompletionRules = {
  plan_order_approved: 'manual',
  material_kitting_confirmed: 'manual',
  pmc_production_plan_released: 'manual',
}
const completionRuleOptions = [{ label: '人工确认完成', value: 'manual' }]
const pmcStageAssignees = computed(() => {
  const selected = pmcStageCodes
    .map(code => stageAssignees.value.find(stage => stage.stage_code === code))
    .filter(Boolean)
  if (selected.length) return selected.slice(0, 3)
  return [
    { stage_code: 'plan_order_approved', stage_name: '审批下推计划订单完成', user_ids: [] },
    { stage_code: 'material_kitting_confirmed', stage_name: '物料齐套确认', user_ids: [] },
    { stage_code: 'pmc_production_plan_released', stage_name: 'PMC 生产计划已下发', user_ids: [] },
  ]
})
function pmcCompletionRule(stageCode) {
  return pmcCompletionRules[stageCode] || 'manual'
}

const erpSyncState = reactive({
  lastSuccess: '今天 10:28:04',
  nextRun: '10:33:00',
  interval: '5',
  window: '08:00–20:00',
})
const syncIntervalOptions = [
  { label: '5 分钟', value: '5' },
  { label: '15 分钟', value: '15' },
  { label: '30 分钟', value: '30' },
]
const syncResults = ref([
  { title: '本次同步 128 单，状态变更 9 单', time: '10:28:04', status: '成功', tone: 'success' },
  { title: '发现 3 个 ERP 订单未匹配', time: '10:23:02', status: '异常', tone: 'warning' },
  { title: '生成采购/委外/自制分支 12 条', time: '10:18:03', status: '成功', tone: 'neutral' },
])

const transitions = ref([])
const matrixCols = computed(() => [
  { title: '节点', key: 'node', width: 140 },
  ...nodes.map(n => ({ title: n.label, key: String(n.id), width: 60 })),
])
const matrixData = computed(() => nodes.map(from => {
  const row = { node: from.label }
  nodes.forEach(to => {
    row[String(to.id)] = transitions.value.some(t => t.from_node === from.id && t.to_node === to.id) ? 'X' : ''
  })
  return row
}))

async function loadTransitions() {
  try { const r = await getTransitions(); transitions.value = r.data } catch {}
}
async function saveTransitions({ from_node: fromNode, targets }) {
  const existing = transitions.value.filter(t => t.from_node === fromNode).map(t => t.to_node)
  const toAdd = targets.filter(x => !existing.includes(x))
  const toDel = existing.filter(x => !targets.includes(x))
  for (const toNode of toAdd) { try { await addTransition({ from_node: fromNode, to_node: toNode }) } catch {} }
  for (const toNode of toDel) {
    const item = transitions.value.find(x => x.from_node === fromNode && x.to_node === toNode)
    if (item) { try { await deleteTransition(item.id) } catch {} }
  }
  message.success('已保存')
  await loadTransitions()
}

const userList = ref([])
const userOptions = computed(() => userList.value.map(u => ({ label: u.display_name || u.wecom_userid, value: u.id })))
async function loadUsers() {
  try { const r = await api.get('/admin/users'); userList.value = r.data } catch {}
}
async function loadStageAssignees() {
  try { const r = await getStageAssignees(); stageAssignees.value = r.data } catch { message.error('资料节点处理人加载失败') }
}
async function saveStageAssignees(stage) {
  try {
    await updateStageAssignees(stage.stage_code, stage.user_ids)
    message.success(`${stage.stage_name}处理人已保存`)
  } catch (e) { message.error(e.response?.data?.detail || '保存失败') }
}
async function savePmcStage(stage) { await saveStageAssignees(stage) }

function showSaveGuidance() {
  message.info('处理人配置请在对应节点行单独保存；流程跳转范围在下方编辑。ERP 定时同步目前为占位展示。')
}
function notifyPlaceholder() { message.info('ERP 同步尚未接入，当前仅保存页面占位设置') }
function requestPlaceholderSync() { message.info('ERP 同步接口尚未接入，本次仅展示占位反馈，不会修改真实订单数据') }
function showSyncLogPlaceholder() { message.info('同步日志将在 ERP 接口接入后开放') }

onMounted(() => {
  loadTransitions()
  loadUsers()
  loadStageAssignees()
})
</script>

<style scoped>
.workflow-config-page { min-height: 100%; padding: 4px 0 32px; color: #182334; }
.page-heading, .card-title-row, .sync-setting-row, .stage-assignee-row { display: flex; align-items: center; }
.page-heading { justify-content: space-between; gap: 24px; margin-bottom: 20px; }
.page-heading h1 { margin: 0; font-size: 28px; line-height: 1.2; font-weight: 700; }
.page-heading p { margin: 8px 0 0; color: #6b7c95; font-size: 14px; }
.top-config-grid { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(340px, .95fr); gap: 18px; align-items: start; }
.sync-column { display: grid; gap: 18px; }
:deep(.pmc-config-card), :deep(.erp-sync-card), :deep(.sync-results-card), :deep(.config-section-card) { border: 1px solid #e4eaf2; border-radius: 12px; box-shadow: 0 8px 24px rgba(38, 61, 89, .06); background: #fff; }
:deep(.erp-sync-card) { border-color: #b8ead4; background: linear-gradient(180deg, #f5fffa 0%, #fff 100%); }
.card-title-row { justify-content: space-between; gap: 12px; font-size: 16px; font-weight: 700; }
.card-title-row a { color: #2563eb; font-size: 13px; font-weight: 500; text-decoration: none; }
.pmc-stage-list { display: grid; }
.pmc-stage-row { display: grid; grid-template-columns: minmax(150px, 1.1fr) minmax(180px, 1.35fr) minmax(130px, 1fr) auto; gap: 10px; padding: 12px 0; border-bottom: 1px solid #edf1f5; }
.pmc-stage-row:last-child { border-bottom: 0; }
.pmc-stage-row strong { align-self: center; font-size: 13px; line-height: 1.45; }
.skip-warning { margin-top: 14px; padding: 10px 12px; border: 1px solid #f3c98a; border-radius: 8px; color: #a45b0a; background: #fff8eb; font-size: 13px; line-height: 1.6; }
.sync-status { display: flex; align-items: center; gap: 8px; color: #118653; font-weight: 700; }
.sync-status > span, .result-dot { width: 8px; height: 8px; flex: 0 0 auto; border-radius: 50%; background: #18a058; }
.sync-time { margin: 14px 0 18px; color: #6b7c95; font-size: 13px; line-height: 1.7; }
.sync-setting-row { justify-content: space-between; gap: 16px; padding: 12px 0; border-top: 1px solid #e7f1ec; }
.sync-setting-row strong { font-size: 13px; }
.sync-setting-row :deep(.n-select), .sync-setting-row :deep(.n-input) { width: 120px; }
.sync-results-card :deep(.n-card__content) { padding-top: 4px; }
.sync-result-row { display: flex; align-items: flex-start; gap: 10px; padding: 9px 0; }
.sync-result-row > div { display: grid; gap: 4px; }
.sync-result-row strong { font-size: 13px; font-weight: 500; }
.sync-result-row small { color: #6b7c95; font-size: 12px; }
.result-dot.warning { background: #f0a020; }
.result-dot.neutral { background: #b9c5d3; }
.lower-config-grid { display: grid; gap: 18px; margin-top: 18px; }
.stage-assignee-list { display: grid; gap: 10px; }
.stage-assignee-row { gap: 12px; }
.stage-assignee-row :deep(.n-select) { flex: 1; }
@media (max-width: 900px) { .top-config-grid { grid-template-columns: 1fr; } }
@media (max-width: 680px) { .page-heading { align-items: flex-start; flex-direction: column; } .pmc-stage-row { grid-template-columns: 1fr; } .stage-assignee-row { align-items: stretch; flex-direction: column; } }
</style>

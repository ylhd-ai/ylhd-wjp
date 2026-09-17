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
              <n-tag type="success" size="small">已启用</n-tag>
            </div>
          </template>
          <div class="sync-status"><span></span>同步正常</div>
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

    <!-- 节点内多级审批配置 -->
    <n-card title="节点内多级审批（多级系统）" class="config-section-card node-version-card" :bordered="false">
      <template #header-extra>
        <n-tag type="info" size="small">编辑节点可一次性配置所有级别（事务化提交）</n-tag>
      </template>
      <n-spin :show="loadingTree">
        <n-space vertical size="medium">
          <n-card v-for="n in nodeTree" :key="n.node_id" size="small" :bordered="true">
            <template #header>
              <n-space align="center">
                <n-tag :type="n.levels.length > 1 ? 'warning' : 'default'" size="small">
                  节点 {{ n.node_id }}
                </n-tag>
                <span style="font-weight:500">{{ nodeLabels[n.node_id] }}</span>
                <n-tag v-if="n.levels.length" type="info" size="small">v{{ n.levels[0].version }}</n-tag>
                <n-tag size="small">{{ n.levels.length }} 个级别</n-tag>
              </n-space>
            </template>
            <template #header-extra>
              <n-space size="small">
                <n-button size="small" @click="showHistory(n)" :disabled="!n.history?.length">
                  历史 ({{ n.history?.length || 0 }})
                </n-button>
                <n-button size="small" type="primary" @click="showEditNode(n)">编辑节点</n-button>
              </n-space>
            </template>

            <n-empty v-if="!n.levels.length" description="暂无级别，订单将无审批人" />
            <n-list v-else bordered>
              <n-list-item v-for="lv in n.levels" :key="lv.id">
                <template #prefix>
                  <n-tag type="info" size="small" style="margin-right:8px">L{{ lv.level_order }}</n-tag>
                </template>
                <n-thing>
                  <template #header>
                    <n-space align="center">
                      <span>{{ lv.name || ('级别 ' + lv.level_order) }}</span>
                      <n-tag size="small" :type="lv.approval_mode === 'parallel' ? 'success' : 'default'">
                        {{ lv.approval_mode === 'parallel' ? '并行' : '顺序' }}
                      </n-tag>
                      <n-tag v-if="lv.approval_mode === 'parallel'" size="small" type="warning">需 {{ lv.required_count }} 人</n-tag>
                      <n-tag v-else size="small" type="default">任一人通过</n-tag>
                    </n-space>
                  </template>
                  <template #description>
                    <n-space size="small" style="margin-top:4px">
                      <n-tag v-for="a in lv.approvers" :key="a.id" size="small">
                        {{ a.user_name }}
                      </n-tag>
                      <n-text v-if="!lv.approvers.length" depth="3" style="font-size:12px">（无审批人）</n-text>
                    </n-space>
                  </template>
                </n-thing>
              </n-list-item>
            </n-list>
            <n-text v-if="n.levels.length" depth="3" style="font-size:12px;margin-top:8px;display:block">
              注：单级别编辑请用节点级编辑弹窗（推荐）。增删审批人请用编辑节点。
            </n-text>
          </n-card>
        </n-space>
      </n-spin>
    </n-card>

    <!-- 节点级编辑弹窗（核心：一个大节点作为一次修改单位） -->
    <n-modal v-model:show="showEditNodeModal" :mask-closable="false" style="width:780px">
      <n-card>
        <template #header>
          <n-space align="center">
            <n-text>编辑节点</n-text>
            <n-tag type="info" size="small">节点 {{ editNodeForm.node_id }}</n-tag>
            <n-tag size="small">{{ nodeLabels[editNodeForm.node_id] }}</n-tag>
            <n-tag v-if="currentNodeVersion" type="info" size="small">v{{ currentNodeVersion }} (当前版本)</n-tag>
          </n-space>
        </template>
        <template #header-extra>
          <n-button size="small" @click="addLevelInEdit">+ 新增级别</n-button>
        </template>

        <n-alert v-if="editNodeForm.inflightWarnings.length" type="warning" :show-icon="true" style="margin-bottom:12px">
          <div v-for="(w, i) in editNodeForm.inflightWarnings" :key="i">{{ w }}</div>
        </n-alert>

        <n-empty v-if="!editNodeForm.levels.length" description="暂无级别，请新增" />
        <n-list v-else bordered>
          <n-list-item v-for="(lv, idx) in editNodeForm.levels" :key="lv.key">
            <template #prefix>
              <n-tag type="info" size="small" style="margin-right:8px">L{{ lv.level_order }}</n-tag>
            </template>
            <n-thing>
              <template #header>
                <n-space align="center" style="margin-bottom:8px">
                  <n-input v-model:value="lv.name" placeholder="级别名称（可选）" size="small" style="width:200px" />
                  <n-radio-group v-model:value="lv.approval_mode" size="small">
                    <n-radio value="parallel">并行</n-radio>
                    <n-radio value="sequential">顺序</n-radio>
                  </n-radio-group>
                  <n-input-number
                    v-if="lv.approval_mode === 'parallel'"
                    v-model:value="lv.required_count"
                    :min="1"
                    :max="99"
                    size="small"
                    style="width:120px"
                    :show-button="false"
                  />
                  <n-text v-if="lv.level_id === 0" depth="3" style="font-size:11px">（新增级别）</n-text>
                </n-space>
              </template>
              <template #description>
                <n-space vertical size="small">
                  <n-space size="small" style="margin-top:4px">
                    <n-tag v-for="(uid, i) in lv.approver_user_ids" :key="i" size="small" closable
                      @close="removeApproverInEdit(lv, uid)">
                      {{ userNameMap[uid] || '#' + uid }}
                    </n-tag>
                    <n-button v-if="lv.approval_mode === 'parallel' || lv.approver_user_ids.length < 1" size="tiny" @click="showAddApproverInEdit(lv)">
                      + 添加审批人
                    </n-button>
                    <n-text v-else depth="3" style="font-size:12px">（顺序模式固定 1 名审批人）</n-text>
                  </n-space>
                </n-space>
              </template>
            </n-thing>
            <template #suffix>
              <n-space vertical size="small" align="center">
                <n-space size="small">
                  <n-button size="tiny" @click="moveLevelInEdit(idx, -1)" :disabled="idx === 0">↑</n-button>
                  <n-button size="tiny" @click="moveLevelInEdit(idx, 1)" :disabled="idx >= editNodeForm.levels.length - 1">↓</n-button>
                </n-space>
                <n-button size="tiny" type="error" quaternary @click="removeLevelInEdit(idx)">删除</n-button>
              </n-space>
            </template>
          </n-list-item>
        </n-list>

        <n-divider />
        <n-alert type="info" :show-icon="false">
          提示：点击下方按钮后，系统将一次性提交该节点所有级别变更（数据库事务），并将该节点发布为新版本
          <span v-if="currentNodeVersion"> <strong>v{{ currentNodeVersion }} → v{{ currentNodeVersion + 1 }}</strong></span>。
          <br/>已有运行订单继续按原版本审批；新订单加载时按新版本审批。
        </n-alert>

        <n-space justify="end" style="margin-top:16px">
          <n-button @click="cancelEditNode">取消</n-button>
          <n-button type="primary" :loading="savingNode" @click="confirmEditNode">
            发布为 v{{ currentNodeVersion ? currentNodeVersion + 1 : '?' }}
          </n-button>
        </n-space>
      </n-card>
    </n-modal>

    <!-- 节点内添加审批人（节点编辑模式下） -->
    <n-modal v-model:show="showAddApproverInEditModal" title="选择审批人">
      <n-card style="width:480px">
        <n-space vertical>
          <n-form-item label="选择用户">
            <n-select v-model:value="addApproverTemp" :options="availableUserOptionsForEdit" multiple filterable placeholder="选择要添加的审批人" />
          </n-form-item>
          <n-space justify="end">
            <n-button @click="showAddApproverInEditModal = false">取消</n-button>
            <n-button type="primary" @click="confirmAddApproverInEdit">保存</n-button>
          </n-space>
        </n-space>
      </n-card>
    </n-modal>

    <!-- 历史版本弹窗（节点级：每个版本是完整大流程快照） -->
    <n-modal v-model:show="showHistoryModal" :title="`节点 ${currentNodeId} 的历史版本（大流程快照）`" style="width:880px">
      <n-card>
        <n-empty v-if="!historyList.length" description="该节点暂无历史版本" />
        <n-space v-else vertical size="medium">
          <n-card
            v-for="snap in historyList"
            :key="snap.version"
            :bordered="true"
            size="small"
            :style="snap.is_current ? 'border: 2px solid #18a058;' : ''"
          >
            <template #header>
              <n-space align="center">
                <n-tag :type="snap.is_current ? 'success' : 'warning'" size="medium">
                  v{{ snap.version }}
                </n-tag>
                <n-tag v-if="snap.is_current" type="success" size="small">当前版本</n-tag>
                <n-text depth="3" style="font-size:12px">
                  完整大流程快照 · {{ snap.levels.length }} 级 · {{ formatHistoryTime(snap.created_at) }}
                </n-text>
              </n-space>
            </template>
            <template #header-extra>
              <n-button
                v-if="!snap.is_current"
                size="small"
                type="primary"
                @click="doRevertNode(snap)"
              >
                整节点回滚到此版本
              </n-button>
            </template>

            <!-- 把所有级别连成一条流程链路：每级一行，级间用 → 连接 -->
            <div style="display:flex;flex-direction:column;gap:8px;padding:4px 0">
              <div v-for="(lv, idx) in snap.levels" :key="lv.id">
                <div v-if="idx > 0" style="text-align:center;color:#bbb;font-size:11px;margin:2px 0">↓</div>
                <div style="display:flex;align-items:center;gap:8px;padding:6px 10px;background:#fafafa;border-radius:4px">
                  <n-tag type="info" size="small">L{{ lv.level_order }}</n-tag>
                  <span style="font-weight:500;min-width:80px">{{ lv.name || ('级别 ' + lv.level_order) }}</span>
                  <n-tag size="small" :type="lv.approval_mode === 'parallel' ? 'success' : 'default'">
                    {{ lv.approval_mode === 'parallel' ? '并行' : '顺序' }}
                  </n-tag>
                  <n-tag v-if="lv.approval_mode === 'parallel'" size="small">需 {{ lv.required_count }} 人</n-tag>
                  <span style="display:flex;gap:4px;flex-wrap:wrap">
                    <n-tag v-for="a in lv.approvers" :key="a.id" size="small">{{ a.user_name }}</n-tag>
                  </span>
                </div>
              </div>
            </div>
          </n-card>
        </n-space>
      </n-card>
    </n-modal>
  </section>
</template>

<script setup>
import { ref, h, computed, onMounted, watch, reactive } from 'vue'
import {
  NSpace, NCard, NDataTable, NButton, NModal, NFormItem, NSelect, NRadioGroup, NRadio, NInputNumber, NInput, NList, NListItem, NThing, NTag, NEmpty, NSpin, NText, NAlert, NDivider, useMessage, useDialog,
} from 'naive-ui'
import NodeTransitionsEditor from '../components/NodeTransitionsEditor.vue'
import {
  getTransitions, addTransition, deleteTransition,
  getNodeTree, editNode, getLevelHistory, revertLevel, getNodeHistory, revertNode, getStageAssignees, updateStageAssignees,
} from '../api/config'
import api from '../api/index'

const message = useMessage()
const dialog = useDialog()
const nodeLabels = { 1: '客户下单', 2: '下ERP订单', 3: '订单评审', 4: '采购订单申请', 5: '出货申请', 6: '出货财务复核' }
const nodes = [1,2,3,4,5,6].map(i => ({ id: i, label: nodeLabels[i] }))
const stageAssignees = ref([])

// PMC 配置与 ERP 同步区是管理页的可视化配置入口。ERP 尚未接入时，
// 这里保留本地占位状态，避免误调用真实 ERP 接口。
const pmcStageCodes = ['pmc_plan_order', 'pmc_material_kit', 'pmc_production_plan']
const pmcCompletionRules = {
  pmc_plan_order: '人工确认完成',
  pmc_material_kit: '人工确认完成',
  pmc_production_plan: '人工确认完成',
}
const completionRuleOptions = [
  { label: '人工确认完成', value: 'manual' },
]
const pmcStageAssignees = computed(() => {
  const selected = stageAssignees.value.filter(stage => {
    const code = String(stage.stage_code || '').toLowerCase()
    const name = String(stage.stage_name || '')
    return code.includes('pmc') || name.includes('PMC') || name.includes('物料齐套') || name.includes('生产计划') || name.includes('下推')
  })
  if (selected.length) return selected.slice(0, 3)
  return [
    { stage_code: 'pmc_plan_order', stage_name: '审批下推计划订单完成', user_ids: [] },
    { stage_code: 'pmc_material_kit', stage_name: '物料齐套确认', user_ids: [] },
    { stage_code: 'pmc_production_plan', stage_name: 'PMC 生产计划已下发', user_ids: [] },
  ]
})
function pmcCompletionRule(stageCode) {
  return pmcCompletionRules[stageCode] || '人工确认完成'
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

// --- Transitions ---
const transitions = ref([])
const matrixCols = computed(() => [
  { title: '节点', key: 'node', width: 140 },
  ...nodes.map(n => ({ title: n.label, key: String(n.id), width: 60 }))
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
async function saveTransitions(d) {
  const { from_node, targets } = d
  const existing = transitions.value.filter(t => t.from_node === from_node).map(t => t.to_node)
  const toAdd = targets.filter(x => !existing.includes(x))
  const toDel = existing.filter(x => !targets.includes(x))
  for (const t of toAdd) { try { await addTransition({ from_node, to_node: t }) } catch {} }
  for (const t of toDel) {
    const item = transitions.value.find(x => x.from_node === from_node && x.to_node === t)
    if (item) { try { await deleteTransition(item.id) } catch {} }
  }
  message.success('已保存')
  await loadTransitions()
}

// --- Multi-Level Config ---
const loadingTree = ref(false)
const nodeTree = ref([])

async function loadNodeTree() {
  loadingTree.value = true
  try {
    const r = await getNodeTree(true)
    nodeTree.value = r.data.nodes
  } finally {
    loadingTree.value = false
  }
}

// --- Node-level edit (Phase 5) ---
const showEditNodeModal = ref(false)
const savingNode = ref(false)
const editNodeForm = reactive({
  node_id: null,
  levels: [],         // working copy with `key` for v-for tracking
  inflightWarnings: [],
})

// 当前编辑节点的版本号（所有 active 级别共享，所以取第一个即可）
const currentNodeVersion = computed(() => {
  if (!editNodeForm.node_id) return null
  const node = nodeTree.value.find(n => n.node_id === editNodeForm.node_id)
  if (!node || !node.levels?.length) return null
  return node.levels[0].version
})

let _keyCounter = 1

function showEditNode(node) {
  editNodeForm.node_id = node.node_id
  editNodeForm.inflightWarnings = []
  editNodeForm.levels = node.levels.map(lv => ({
    key: `k${_keyCounter++}`,
    level_id: lv.id,
    level_order: lv.level_order,
    currentVersion: lv.version,
    name: lv.name || '',
    approval_mode: lv.approval_mode,
    required_count: lv.required_count,
    approver_user_ids: lv.approvers.map(a => a.user_id),
  }))
  showEditNodeModal.value = true
}

function addLevelInEdit() {
  const nextOrder = editNodeForm.levels.length > 0
    ? Math.max(...editNodeForm.levels.map(l => l.level_order)) + 1
    : 1
  editNodeForm.levels.push({
    key: `k${_keyCounter++}`,
    level_id: 0,  // 0 = new
    level_order: nextOrder,
    currentVersion: 1,
    name: '',
    approval_mode: 'parallel',
    required_count: 1,
    approver_user_ids: [],
  })
}

function removeLevelInEdit(idx) {
  const lv = editNodeForm.levels[idx]
  const doRemove = () => {
    editNodeForm.levels.splice(idx, 1)
    // 重新分配 level_order 使其连续（关键：避免 L1 被删后 L2 还是 L2）
    editNodeForm.levels.forEach((item, i) => { item.level_order = i + 1 })
  }
  if (lv.level_id === 0) {
    // Brand new, never committed -> just remove
    doRemove()
    return
  }
  dialog.warning({
    title: '删除级别',
    content: `确定要删除 L${lv.level_order} 吗？后续级别会自动重排。\n（该级别历史数据将保留，但不再被新订单使用）`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: doRemove,
  })
}

function moveLevelInEdit(idx, dir) {
  const newIdx = idx + dir
  if (newIdx < 0 || newIdx >= editNodeForm.levels.length) return
  const arr = editNodeForm.levels
  ;[arr[idx], arr[newIdx]] = [arr[newIdx], arr[idx]]
  // 重新分配 level_order 使其连续
  arr.forEach((lv, i) => { lv.level_order = i + 1 })
}

function removeApproverInEdit(lv, uid) {
  if (lv.approval_mode === 'sequential' && lv.approver_user_ids.length <= 1) {
    message.warning('顺序模式必须保留 1 名审批人'); return
  }
  lv.approver_user_ids = lv.approver_user_ids.filter(x => x !== uid)
  // 钳制 required_count
  if (lv.approval_mode === 'parallel') {
    if (lv.approver_user_ids.length < 1) lv.required_count = 1
    else if (lv.required_count > lv.approver_user_ids.length) lv.required_count = lv.approver_user_ids.length
  }
}

// --- 添加审批人（在编辑模式下）---
const showAddApproverInEditModal = ref(false)
const addApproverTemp = ref([])
const editingLevelRef = ref(null)

function showAddApproverInEdit(lv) {
  editingLevelRef.value = lv
  addApproverTemp.value = []
  showAddApproverInEditModal.value = true
}
function confirmAddApproverInEdit() {
  const lv = editingLevelRef.value
  if (!lv) return
  if (lv.approval_mode === 'sequential' && addApproverTemp.value.length > 1) {
    message.warning('顺序模式只能选 1 名审批人'); return
  }
  if (lv.approval_mode === 'parallel' && addApproverTemp.value.length < 1) {
    message.warning('并行模式至少选 1 名审批人'); return
  }
  if (lv.approval_mode === 'sequential') {
    // 替换
    lv.approver_user_ids = [addApproverTemp.value[0]]
  } else {
    // 合并去重
    const set = new Set([...lv.approver_user_ids, ...addApproverTemp.value])
    lv.approver_user_ids = [...set]
  }
  showAddApproverInEditModal.value = false
  addApproverTemp.value = []
}
const availableUserOptionsForEdit = computed(() => {
  if (!editingLevelRef.value) return []
  const existing = new Set(editingLevelRef.value.approver_user_ids)
  return userList.value
    .filter(u => !existing.has(u.id))
    .map(u => ({ label: u.display_name || u.wecom_userid, value: u.id }))
})

function cancelEditNode() {
  showEditNodeModal.value = false
  editNodeForm.levels = []
  editNodeForm.inflightWarnings = []
}

async function confirmEditNode() {
  if (!editNodeForm.levels.length) {
    message.error('至少保留 1 个级别'); return
  }
  for (const lv of editNodeForm.levels) {
    if (!lv.approver_user_ids.length) {
      message.error(`L${lv.level_order} 至少需要 1 名审批人`); return
    }
    if (lv.approval_mode === 'parallel') {
      if (lv.required_count < 1 || lv.required_count > lv.approver_user_ids.length) {
        message.error(`L${lv.level_order} 需通过人数必须在 1..${lv.approver_user_ids.length} 之间`); return
      }
    }
  }
  savingNode.value = true
  try {
    const payload = {
      levels: editNodeForm.levels.map(lv => ({
        level_id: lv.level_id,
        level_order: lv.level_order,
        name: lv.name || '',
        approval_mode: lv.approval_mode,
        required_count: lv.approval_mode === 'parallel' ? lv.required_count : 1,
        approver_user_ids: [...lv.approver_user_ids],
      })),
    }
    await editNode(editNodeForm.node_id, payload)
    const newV = currentNodeVersion.value ? currentNodeVersion.value + 1 : '?'
    message.success(`节点已发布为 v${newV}`)
    showEditNodeModal.value = false
    editNodeForm.levels = []
    await loadNodeTree()
  } catch (e) {
    const detail = e.response?.data?.detail
    if (Array.isArray(detail)) {
      message.error(detail.map(d => d.msg).join('; '))
    } else {
      message.error(detail || '保存失败')
    }
  } finally {
    savingNode.value = false
  }
}

// --- 历史 ---
const showHistoryModal = ref(false)
const historyList = ref([])
const currentNodeId = ref(null)

function formatHistoryTime(t) {
  if (!t) return ''
  const d = new Date(t)
  if (isNaN(d.getTime())) return t
  const pad = n => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

async function showHistory(node) {
  currentNodeId.value = node.node_id
  showHistoryModal.value = true
  historyList.value = []
  try {
    const r = await getNodeHistory(node.node_id)
    historyList.value = r.data
  } catch (e) {
    message.error('加载历史失败')
  }
}

async function doRevertNode(snap) {
  dialog.warning({
    title: '回滚确认',
    content: `确定要把节点 ${currentNodeId.value} 回滚到 v${snap.version} 的内容吗？\n\n这会发布一个新版本（内容来自 v${snap.version}），不影响运行中的订单。`,
    positiveText: '确认回滚',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await revertNode(currentNodeId.value, snap.version)
        message.success(`节点 ${currentNodeId.value} 已发布为新版本`)
        showHistoryModal.value = false
        await loadNodeTree()
      } catch (e) {
        message.error(e.response?.data?.detail || '回滚失败')
      }
    },
  })
}

const userList = ref([])
const userOptions = computed(() => userList.value.map(u => ({ label: u.display_name || u.wecom_userid, value: u.id })))
const userNameMap = computed(() => {
  const m = {}
  for (const u of userList.value) m[u.id] = u.display_name || u.wecom_userid
  return m
})
async function loadUsers() {
  try { const r = await api.get('/admin/users'); userList.value = r.data } catch {}
}
async function loadStageAssignees() {
  try { const r = await getStageAssignees(); stageAssignees.value = r.data } catch { message.error('资料节点处理人加载失败') }
}
async function savePmcStage(stage) {
  await saveStageAssignees(stage)
}

function showSaveGuidance() {
  dialog.info({
    title: '保存配置说明',
    content: '处理人配置请在对应节点行单独保存；流程跳转范围和多级审批配置仍使用下方原有编辑入口。ERP 定时同步目前为占位展示，待后续接入真实接口。',
    positiveText: '知道了',
  })
}

function notifyPlaceholder() {
  message.info('ERP 同步尚未接入，当前仅保存页面占位设置')
}

function requestPlaceholderSync() {
  const now = new Date()
  const pad = n => String(n).padStart(2, '0')
  const time = `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`
  erpSyncState.lastSuccess = `今天 ${time}`
  message.info('ERP 同步接口尚未接入，本次仅更新占位反馈')
}

function showSyncLogPlaceholder() {
  message.info('同步日志将在 ERP 接口接入后开放')
}

async function saveStageAssignees(stage) {
  try {
    await updateStageAssignees(stage.stage_code, stage.user_ids)
    message.success(`${stage.stage_name}处理人已保存`)
  } catch (e) { message.error(e.response?.data?.detail || '保存失败') }
}

onMounted(() => {
  loadTransitions()
  loadUsers()
  loadStageAssignees()
  loadNodeTree()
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

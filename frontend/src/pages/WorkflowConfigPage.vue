<template>
  <n-space vertical size="large">
    <NodeTransitionsEditor :nodes="nodes" :transitions="transitions" @save="saveTransitions" />
    <n-card title="当前规则总览（矩阵视图）">
      <n-data-table :columns="matrixCols" :data="matrixData" :bordered="true" size="small" :pagination="false" />
    </n-card>
    <n-card title="节点审批人分配">
      <template #header-extra>
        <n-button size="small" type="primary" @click="showAddApprover">+ 绑定审批人到节点</n-button>
      </template>
      <n-data-table :columns="approverCols" :data="approverData" size="small" :pagination="false" :loading="loadingApprovers" />
    </n-card>
    <n-modal v-model:show="showAddModal" title="绑定审批人">
      <n-card style="width:420px">
        <n-space vertical>
          <n-form-item label="节点">
            <n-select v-model:value="newBinding.node_id" :options="nodeOptions" placeholder="选择节点" />
          </n-form-item>
          <n-form-item label="审批人">
            <n-select v-model:value="newBinding.user_id" :options="userOptions" placeholder="选择用户" />
          </n-form-item>
          <n-form-item label="模式">
            <n-select v-model:value="newBinding.approval_mode" :options="modeOpts" />
          </n-form-item>
          <n-button type="primary" block @click="doAddApprover">确认绑定</n-button>
        </n-space>
      </n-card>
    </n-modal>
  </n-space>
</template>

<script setup>
import { ref, h, computed, onMounted } from 'vue'
import { NSpace, NCard, NDataTable, NButton, NModal, NFormItem, NSelect, useMessage } from 'naive-ui'
import NodeTransitionsEditor from '../components/NodeTransitionsEditor.vue'
import { getTransitions, addTransition, deleteTransition, getNodeApprovers, addNodeApprover, updateNodeApprover, deleteNodeApprover } from '../api/config'
import api from '../api/index'

const message = useMessage()
const nodeLabels = { 1: '订单录入与初审', 2: '技术评审/工艺设计', 3: '生产排期', 4: '生产执行', 5: '质检验收', 6: '尾款结清' }
const nodes = [1,2,3,4,5,6].map(i => ({ id: i, label: nodeLabels[i] }))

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

// --- Approvers ---
const loadingApprovers = ref(false)
const approvers = ref([])
const userList = ref([])
const showAddModal = ref(false)
const newBinding = ref({ node_id: 1, user_id: null, approval_mode: 'any' })
const nodeOptions = [1,2,3,4,5,6].map(i => ({ label: nodeLabels[i], value: i }))
const userOptions = computed(() => userList.value.map(u => ({ label: u.display_name || u.wecom_userid, value: u.id })))
const modeOpts = [{ label: '任意一人（抢单）', value: 'any' }, { label: '全部通过（会签）', value: 'all' }]
const approverCols = [
  { title: '节点', key: 'node', width: 160, render(r) { return nodeLabels[r.node_id] || r.node_id } },
  { title: '审批人', key: 'user_name', width: 120 },
  { title: '模式', key: 'approval_mode', width: 140, render(r) { return h(NSelect, { value: r.approval_mode, options: modeOpts, size: 'small', onUpdateValue: (v) => changeMode(r, v) }) } },
  { title: '操作', key: 'actions', width: 80, render(r) { return h(NButton, { size: 'small', type: 'error', quaternary: true, onClick: () => removeApprover(r) }, { default: () => '移除' }) } },
]

async function loadApprovers() {
  loadingApprovers.value = true
  try { const r = await getNodeApprovers(); approvers.value = r.data } catch {} finally { loadingApprovers.value = false }
}
const approverData = computed(() => approvers.value)
function showAddApprover() { newBinding.value = { node_id: 1, user_id: userList.value[0]?.id || null, approval_mode: 'any' }; showAddModal.value = true }
async function doAddApprover() {
  try { await addNodeApprover(newBinding.value); showAddModal.value = false; message.success('已绑定'); await loadApprovers() }
  catch (e) { message.error(e.response?.data?.detail || '绑定失败') }
}
async function changeMode(r, v) {
  try { await updateNodeApprover(r.id, { approval_mode: v }); r.approval_mode = v; message.success('已更新') } catch {}
}
async function removeApprover(r) {
  try { await deleteNodeApprover(r.id); await loadApprovers(); message.success('已移除') } catch {}
}

async function loadUsers() {
  try { const r = await api.get('/admin/users'); userList.value = r.data } catch {}
}

onMounted(() => { loadTransitions(); loadApprovers(); loadUsers() })
</script>
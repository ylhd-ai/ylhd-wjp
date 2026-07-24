<template>
  <n-card title="用户管理">
    <n-space vertical size="large">
      <n-space>
        <n-button @click="syncUsers" :loading="syncing">同步企微用户</n-button>
      </n-space>
      <OrderTable :columns="columns" :data="users" :pagination="false" :loading="loading" />
    </n-space>
    <n-modal v-model:show="showEdit" title="编辑用户">
      <n-card v-if="editUser" style="width:440px">
        <n-space vertical>
          <n-form-item label="企微 UserID"><n-text>{{ editUser.wecom_userid }}</n-text></n-form-item>
          <n-form-item label="姓名"><n-text>{{ editUser.display_name }}</n-text></n-form-item>
          <n-form-item label="角色">
            <n-select v-model:value="editUser.role" :options="roleOpts" />
          </n-form-item>
          <n-form-item label="审批节点">
            <n-select v-model:value="editUser.approver_node_ids" multiple :options="nodeOpts" placeholder="选择负责的审批节点" />
          </n-form-item>
          <n-form-item label="启用">
            <n-switch v-model:value="editUser.is_active" />
          </n-form-item>
          <n-button type="primary" block @click="saveUser">保存</n-button>
        </n-space>
      </n-card>
    </n-modal>
  </n-card>
</template>

<script setup>
import { ref, h, onMounted } from 'vue'
import { NCard, NSpace, NButton, NModal, NFormItem, NSelect, NText, NSwitch, NTag, useMessage } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { getAdminUsers, updateAdminUser, syncUsers as syncUsersApi } from '../api/config'

const message = useMessage()
const users = ref([]); const loading = ref(false); const syncing = ref(false)
const showEdit = ref(false); const editUser = ref(null)
const roleOpts = [{ label: '管理员', value: 'admin' }, { label: '审批人', value: 'approver' }, { label: '观察者', value: 'viewer' }]
const nodeLabels = { 1: '订单录入', 2: '技术评审', 3: '生产排期', 4: '生产执行', 5: '质检验收', 6: '尾款结清' }
const nodeOpts = [1,2,3,4,5,6].map(i => ({ label: nodeLabels[i], value: i }))
const wecomStatusMap = { 1: '启用', 0: '已禁用' }

const columns = [
  { title: '企微UserID', key: 'wecom_userid', width: 130 },
  { title: '姓名', key: 'display_name', width: 100 },
  { title: '角色', key: 'role', width: 90, render(r) { const m = { admin: '管理员', approver: '审批人', viewer: '观察者' }; return m[r.role] || r.role } },
  { title: '企微状态', key: 'wecom_status', width: 90, render(r) { return h(NTag, { type: r.wecom_status === 1 ? 'success' : 'error', size: 'small' }, { default: () => wecomStatusMap[r.wecom_status] || r.wecom_status }) } },
  { title: '负责节点', key: 'approver_node_ids', width: 150, render(r) { return (r.role === 'approver' || r.role === 'viewer') ? (r.approver_node_ids || []).map(i => nodeLabels[i] || i).join(', ') : '-' } },
  { title: '操作', key: 'actions', width: 80, render(r) { return h(NButton, { size: 'small', onClick: () => openEdit(r) }, { default: () => '编辑' }) } }
]

async function fetch() {
  loading.value = true
  try { const r = await getAdminUsers(); users.value = r.data } catch {} finally { loading.value = false }
}
async function doSync() {
  syncing.value = true
  try { await syncUsersApi(); message.success('同步完成'); await fetch() }
  catch (e) { message.error('同步失败') } finally { syncing.value = false }
}
function openEdit(user) {
  editUser.value = { ...user, approver_node_ids: [...(user.approver_node_ids || [])] }
  showEdit.value = true
}
async function saveUser() {
  try {
    await updateAdminUser(editUser.value.id, {
      role: editUser.value.role,
      is_active: editUser.value.is_active,
      approver_node_ids: editUser.value.approver_node_ids,
    })
    message.success('已保存'); showEdit.value = false; await fetch()
  } catch (e) { message.error(e.response?.data?.detail || '保存失败') }
}
onMounted(fetch)
</script>
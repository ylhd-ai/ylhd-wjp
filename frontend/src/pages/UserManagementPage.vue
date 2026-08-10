<template>
  <n-card title="用户管理" class="page-card">
    <n-space vertical size="large">
      <n-space>
        <n-button @click="syncUsers" :loading="syncing">同步企微用户</n-button>
        <n-text depth="3" style="font-size:12px">
          提示：节点的审批人分配请到「流程配置」中编辑节点级别时设置。
        </n-text>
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
          <n-form-item label="负责节点">
            <n-text depth="3" style="font-size:12px">
              {{ editNodeSummary || '（无）' }}
            </n-text>
            <n-text depth="3" style="font-size:11px;display:block;margin-top:4px;color:#999">
              在「流程配置 → 编辑节点」中调整各节点的审批人
            </n-text>
          </n-form-item>
          <n-form-item label="订单录入权限">
            <n-switch v-model:value="editUser.can_create_orders" />
          </n-form-item>
          <n-form-item label="启用">
            <n-switch v-model:value="editUser.is_active" />
          </n-form-item>
          <n-form-item label="新密码">
            <n-input v-model:value="newPassword" type="password" show-password-on="click" placeholder="至少 6 位；留空则不修改" />
          </n-form-item>
          <n-button type="primary" block @click="saveUser">保存</n-button>
          <n-button v-if="shouldShowPasswordResetButton(newPassword)" type="warning" block :loading="resettingPassword" @click="resetPassword">重置密码</n-button>
        </n-space>
      </n-card>
    </n-modal>
  </n-card>
</template>

<script>
export function shouldShowPasswordResetButton() {
  return true
}
</script>

<script setup>
import { ref, h, computed, onMounted } from 'vue'
import { NCard, NSpace, NButton, NModal, NFormItem, NSelect, NText, NSwitch, NTag, useMessage } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import { getAdminUsers, updateAdminUser, resetAdminUserPassword, syncUsers as syncUsersApi } from '../api/config'

const message = useMessage()
const users = ref([]); const loading = ref(false); const syncing = ref(false)
const showEdit = ref(false); const editUser = ref(null); const newPassword = ref(''); const resettingPassword = ref(false)
const roleOpts = [{ label: '管理员', value: 'admin' }, { label: '审批人', value: 'approver' }, { label: '观察者', value: 'viewer' }]
const nodeLabels = { 1: '客户下单', 2: '下ERP订单', 3: '订单评审', 4: '采购订单申请', 5: '出货申请', 6: '出货财务复核' }
const wecomStatusMap = { 1: '启用', 0: '已禁用' }

const editNodeSummary = computed(() => {
  if (!editUser.value?.approver_node_ids?.length) return ''
  return editUser.value.approver_node_ids.map(i => nodeLabels[i] || ('节点' + i)).join('、')
})

const columns = [
  { title: '企微UserID', key: 'wecom_userid', width: 130 },
  { title: '姓名', key: 'display_name', width: 100 },
  { title: '角色', key: 'role', width: 90, render(r) { const m = { admin: '管理员', approver: '审批人', viewer: '观察者' }; return m[r.role] || r.role } },
  { title: '企微状态', key: 'wecom_status', width: 90, render(r) { return h(NTag, { type: r.wecom_status === 1 ? 'success' : 'error', size: 'small' }, { default: () => wecomStatusMap[r.wecom_status] || r.wecom_status }) } },
  { title: '录入权限', key: 'can_create_orders', width: 90, render(r) { return r.can_create_orders ? '允许' : '禁止' } },
  { title: '负责节点', key: 'approver_node_ids', width: 200, render(r) {
      const ids = r.approver_node_ids || []
      if (!ids.length) return h(NText, { depth: 3 }, { default: () => '（未分配）' })
      return ids.map(i => nodeLabels[i] || ('节点' + i)).join('、')
    }
  },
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
  editUser.value = { ...user }
  newPassword.value = ''
  showEdit.value = true
}
async function resetPassword() {
  if (newPassword.value.length < 6) {
    message.warning('新密码至少需要 6 位')
    return
  }
  resettingPassword.value = true
  try {
    await resetAdminUserPassword(editUser.value.id, newPassword.value)
    newPassword.value = ''
    message.success('密码已重置')
  } catch (e) {
    message.error(e.response?.data?.detail || '密码重置失败')
  } finally { resettingPassword.value = false }
}

async function saveUser() {
  try {
    // approver_node_ids is now derived from level_approvers and is
    // read-only here. Only role + is_active are user-editable.
    await updateAdminUser(editUser.value.id, {
      role: editUser.value.role,
      can_create_orders: editUser.value.can_create_orders,
      is_active: editUser.value.is_active,
    })
    message.success('已保存'); showEdit.value = false; await fetch()
  } catch (e) { message.error(e.response?.data?.detail || '保存失败') }
}
onMounted(fetch)
</script>

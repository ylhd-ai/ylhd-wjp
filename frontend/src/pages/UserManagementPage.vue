<template>
  <section class="user-management-page">
    <header class="page-heading">
      <div>
        <h1>人员管理</h1>
        <p>管理员手动启用系统人员、分配角色和订单录入权限；节点处理范围由当前已发布流程版本统一计算。</p>
      </div>
      <n-button :loading="loading" @click="fetchUsers">刷新列表</n-button>
    </header>

    <n-alert v-if="errorMessage" type="error" closable @close="errorMessage = ''">{{ errorMessage }}</n-alert>

    <n-card :bordered="false" class="page-card">
      <n-data-table :columns="columns" :data="users" :pagination="false" :loading="loading" :scroll-x="940" />
    </n-card>

    <n-modal v-model:show="showEdit" preset="card" title="编辑人员" style="width: min(520px, calc(100vw - 32px))">
      <n-form v-if="editUser" label-placement="top">
        <n-form-item label="系统账号"><n-text>{{ editUser.wecom_userid }}</n-text></n-form-item>
        <n-form-item label="姓名"><n-text>{{ editUser.display_name }}</n-text></n-form-item>
        <n-form-item label="角色"><n-select v-model:value="editUser.role" :options="roleOptions" /></n-form-item>
        <n-form-item label="当前已发布版本负责节点">
          <n-text depth="3">{{ stageSummary(editUser) || '（未分配）' }}</n-text>
          <template #feedback>该字段只读，请在“流程配置”中调整节点处理人后发布全局版本。</template>
        </n-form-item>
        <n-grid :cols="2" :x-gap="16" responsive="screen" item-responsive>
          <n-form-item-gi span="1 s:2" label="订单录入权限"><n-switch v-model:value="editUser.can_create_orders" /></n-form-item-gi>
          <n-form-item-gi span="1 s:2" label="启用状态"><n-switch v-model:value="editUser.is_active" /></n-form-item-gi>
        </n-grid>
        <n-collapse>
          <n-collapse-item title="本地登录密码" name="local-password">
            <n-space vertical>
              <n-input v-model:value="newPassword" type="password" show-password-on="click" placeholder="至少 6 位；留空则不修改" />
              <n-button v-if="shouldShowPasswordResetButton(newPassword)" type="warning" :loading="resettingPassword" @click="resetPassword">更新本地登录密码</n-button>
            </n-space>
          </n-collapse-item>
        </n-collapse>
      </n-form>
      <template #footer>
        <n-space justify="end"><n-button @click="showEdit = false">取消</n-button><n-button type="primary" :loading="saving" @click="saveUser">保存人员设置</n-button></n-space>
      </template>
    </n-modal>
  </section>
</template>

<script>
export function shouldShowPasswordResetButton() {
  return true
}
</script>

<script setup>
import { h, onMounted, ref } from 'vue'
import {
  NAlert, NButton, NCard, NCollapse, NCollapseItem, NDataTable, NForm, NFormItem, NFormItemGi,
  NGrid, NInput, NModal, NSelect, NSpace, NSwitch, NTag, NText, useMessage,
} from 'naive-ui'
import { getAdminUsers, resetAdminUserPassword, updateAdminUser } from '../api/config'

const message = useMessage()
const users = ref([])
const loading = ref(false)
const saving = ref(false)
const resettingPassword = ref(false)
const errorMessage = ref('')
const showEdit = ref(false)
const editUser = ref(null)
const newPassword = ref('')
const roleOptions = [
  { label: '管理员', value: 'admin' },
  { label: '业务处理人', value: 'approver' },
  { label: '观察者', value: 'viewer' },
]

const columns = [
  { title: '系统账号', key: 'wecom_userid', minWidth: 150 },
  { title: '姓名', key: 'display_name', width: 120 },
  { title: '角色', key: 'role', width: 120, render: row => ({ admin: '管理员', approver: '业务处理人', viewer: '观察者' }[row.role] || row.role) },
  { title: '状态', key: 'is_active', width: 100, render: row => h(NTag, { type: row.is_active ? 'success' : 'default', size: 'small' }, { default: () => row.is_active ? '已启用' : '已停用' }) },
  { title: '录入权限', key: 'can_create_orders', width: 110, render: row => row.can_create_orders ? '允许' : '禁止' },
  { title: '当前已发布版本负责节点', key: 'assigned_stage_codes', minWidth: 240, render: row => stageSummary(row) || '（未分配）' },
  { title: '操作', key: 'actions', width: 88, fixed: 'right', render: row => h(NButton, { size: 'small', onClick: () => openEdit(row) }, { default: () => '编辑' }) },
]

function stageSummary(user) {
  return (user.assigned_stage_codes || []).join('、')
}
function errorDetail(error, fallback) {
  return error.response?.data?.detail || fallback
}
async function fetchUsers() {
  loading.value = true
  errorMessage.value = ''
  try {
    users.value = (await getAdminUsers()).data || []
  } catch (error) {
    errorMessage.value = errorDetail(error, '人员列表加载失败。')
  } finally {
    loading.value = false
  }
}
function openEdit(user) {
  editUser.value = { ...user, assigned_stage_codes: [...(user.assigned_stage_codes || [])] }
  newPassword.value = ''
  showEdit.value = true
}
async function saveUser() {
  saving.value = true
  try {
    await updateAdminUser(editUser.value.id, {
      role: editUser.value.role,
      is_active: editUser.value.is_active,
      can_create_orders: editUser.value.can_create_orders,
    })
    message.success('人员设置已保存')
    showEdit.value = false
    await fetchUsers()
  } catch (error) {
    errorMessage.value = errorDetail(error, '人员设置保存失败。')
  } finally {
    saving.value = false
  }
}
async function resetPassword() {
  if (newPassword.value.length < 6) {
    message.warning('本地登录密码至少需要 6 位')
    return
  }
  resettingPassword.value = true
  try {
    await resetAdminUserPassword(editUser.value.id, newPassword.value)
    newPassword.value = ''
    message.success('本地登录密码已更新')
  } catch (error) {
    errorMessage.value = errorDetail(error, '本地登录密码更新失败。')
  } finally {
    resettingPassword.value = false
  }
}

onMounted(fetchUsers)
</script>

<style scoped>
.user-management-page { display: grid; gap: 18px; color: #182334; }
.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 18px; }
.page-heading h1 { margin: 0; font-size: 28px; }
.page-heading p { margin: 8px 0 0; color: #6b7c95; font-size: 13px; }
:deep(.page-card) { border: 1px solid #e3eaf2; border-radius: 14px; box-shadow: 0 10px 28px rgba(36, 61, 88, .06); }
@media (max-width: 680px) { .page-heading { align-items: flex-start; flex-direction: column; } }
</style>

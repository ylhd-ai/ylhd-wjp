<template>
  <section class="user-management-page">
    <header class="page-heading">
      <div>
        <h1>业务权限</h1>
        <p>管理员只维护业务角色与业务操作权限；账号创建、启停和登录密码由开发者管理员维护。</p>
      </div>
      <n-button :loading="loading" @click="fetchUsers">刷新列表</n-button>
    </header>
    <n-alert v-if="errorMessage" type="error">{{ errorMessage }}</n-alert>
    <n-card :bordered="false" class="page-card">
      <n-data-table :columns="columns" :data="users" :pagination="false" :loading="loading" :scroll-x="880" />
    </n-card>
    <n-modal v-model:show="showEdit" preset="card" title="编辑业务权限" style="width: min(520px, calc(100vw - 32px))">
      <n-form v-if="editUser" label-placement="top">
        <n-form-item label="系统账号"><n-text>{{ editUser.wecom_userid }}</n-text></n-form-item>
        <n-form-item label="姓名"><n-text>{{ editUser.display_name }}</n-text></n-form-item>
        <n-form-item label="业务角色">
          <n-select v-model:value="editUser.role" :options="roleOptions" />
        </n-form-item>
        <n-form-item label="订单录入权限"><n-switch v-model:value="editUser.can_create_orders" /></n-form-item>
        <n-form-item label="账号状态">
          <n-tag :type="editUser.is_active ? 'success' : 'default'">{{ editUser.is_active ? '启用' : '停用（由开发者管理员维护）' }}</n-tag>
        </n-form-item>
        <n-form-item label="部门"><n-select v-model:value="editUser.department_id" clearable :options="departmentOptions" /></n-form-item>
      </n-form>
      <template #footer>
        <n-space justify="end">
          <n-button @click="showEdit = false">取消</n-button>
          <n-button type="primary" :loading="saving" @click="saveUser">保存业务权限</n-button>
        </n-space>
      </template>
    </n-modal>
  </section>
</template>

<script setup>
import { computed, h, onMounted, ref } from 'vue'
import { NAlert, NButton, NCard, NDataTable, NForm, NFormItem, NModal, NSelect, NSpace, NSwitch, NTag, NText, useMessage } from 'naive-ui'
import { getAdminUsers, getDepartments, updateAdminUser } from '../api/config'
import { stageLabels } from '../utils/constants'

const message = useMessage()
const users = ref([])
const loading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const showEdit = ref(false)
const editUser = ref(null)
const roleOptions = [
  { label: '业务管理员', value: 'admin' },
  { label: '普通用户', value: 'user' },
]
const departments = ref([])
const departmentOptions = computed(() => departments.value.map(item => ({ label: item.name, value: item.id })))
const roleLabels = { admin: '业务管理员', user: '普通用户', viewer: '普通用户', approver: '普通用户' }
const columns = [
  { title: '系统账号', key: 'wecom_userid', minWidth: 160 },
  { title: '姓名', key: 'display_name', width: 120 },
  { title: '业务角色', key: 'role', width: 130, render: row => roleLabels[row.role] || row.role },
  { title: '账号状态', key: 'is_active', width: 110, render: row => h(NTag, { type: row.is_active ? 'success' : 'default', size: 'small' }, { default: () => row.is_active ? '已启用' : '已停用' }) },
  { title: '订单录入', key: 'can_create_orders', width: 110, render: row => row.can_create_orders ? '允许' : '禁止' },
  { title: '负责节点', key: 'assigned_stage_codes', minWidth: 220, render: row => (row.assigned_stage_codes || []).map(code => stageLabels[code] || code).join('、') || '（未分配）' },
  { title: '操作', key: 'actions', width: 88, fixed: 'right', render: row => h(NButton, { size: 'small', onClick: () => openEdit(row) }, { default: () => '编辑' }) },
]

function detail(error, fallback) { return error.response?.data?.detail || fallback }
async function fetchUsers() {
  try { departments.value = (await getDepartments()).data || [] } catch (error) { errorMessage.value = detail(error, '部门列表加载失败') }
  loading.value = true
  errorMessage.value = ''
  try { users.value = (await getAdminUsers()).data || [] }
  catch (error) { errorMessage.value = detail(error, '人员列表加载失败') }
  finally { loading.value = false }
}
function openEdit(user) { editUser.value = { ...user, role: user.role === 'admin' ? 'admin' : 'user' }; showEdit.value = true }
async function saveUser() {
  saving.value = true
  try {
    await updateAdminUser(editUser.value.id, { role: editUser.value.role, can_create_orders: editUser.value.can_create_orders, department_id: editUser.value.department_id ?? null })
    message.success('业务权限已保存')
    showEdit.value = false
    await fetchUsers()
  } catch (error) { errorMessage.value = detail(error, '业务权限保存失败') }
  finally { saving.value = false }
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

<template>
  <section class="developer-users-page">
    <PageScrollFrame>
    <template #fixed>
    <PageContext class="compact-page-context">

    <header class="page-heading">
      <div>
        <h1>账号管理</h1>
        <p>开发者管理员负责账号生命周期、登录密码和启用状态；此页面不展示订单、客户或金额数据。</p>
      </div>
      <n-space>
        <n-button :loading="loading" @click="runWithPreservedScroll(loadUsers)">刷新</n-button>
        <n-button type="primary" @click="showCreate = true">新建账号</n-button>
      </n-space>
    </header>
    </PageContext>
    </template>
    <n-alert v-if="errorMessage" type="error">{{ errorMessage }}</n-alert>
    <n-card :bordered="false" class="page-card">
      <n-data-table :columns="columns" :data="users" :loading="loading" :pagination="false" />
    </n-card>

    <n-modal v-model:show="showCreate" preset="card" title="新建业务账号" style="width: min(520px, calc(100vw - 32px))">
      <n-form label-placement="top">
        <n-form-item label="企业微信 UserID"><n-input v-model:value="newUser.wecom_userid" /></n-form-item>
        <n-form-item label="姓名"><n-input v-model:value="newUser.display_name" /></n-form-item>
        <n-form-item label="初始密码"><n-input v-model:value="newUser.password" type="password" show-password-on="click" /></n-form-item>
      </n-form>
      <template #footer>
        <n-space justify="end">
          <n-button @click="showCreate = false">取消</n-button>
          <n-button type="primary" :loading="saving" @click="createUser">创建账号</n-button>
        </n-space>
      </template>
    </n-modal>

    <n-modal v-model:show="showPassword" preset="card" title="重置登录密码" style="width: min(420px, calc(100vw - 32px))">
      <n-form label-placement="top">
        <n-form-item label="新密码"><n-input v-model:value="password" type="password" show-password-on="click" /></n-form-item>
      </n-form>
      <template #footer>
        <n-space justify="end">
          <n-button @click="showPassword = false">取消</n-button>
          <n-button type="primary" :loading="saving" @click="savePassword">确认重置</n-button>
        </n-space>
      </template>
    </n-modal>
  </PageScrollFrame>
  </section>
</template>

<script setup>
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { h, onMounted, ref } from 'vue'
import { NAlert, NButton, NCard, NDataTable, NForm, NFormItem, NInput, NModal, NSpace, NSwitch, NTag, useMessage } from 'naive-ui'
import { createDeveloperUser, getDeveloperUsers, resetDeveloperUserPassword, updateDeveloperUserStatus } from '../api/developer'
import { runWithPreservedScroll } from '../utils/scroll-position'

const message = useMessage()
const users = ref([])
const loading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const showCreate = ref(false)
const showPassword = ref(false)
const password = ref('')
const passwordUserId = ref(null)
const newUser = ref({ wecom_userid: '', display_name: '', password: '' })

const columns = [
  { title: '企业微信 UserID', key: 'wecom_userid', minWidth: 180 },
  { title: '姓名', key: 'display_name', width: 140 },
  { title: '账号状态', key: 'is_active', width: 120, render: row => h(NSwitch, { value: row.is_active, onUpdateValue: value => changeStatus(row, value) }) },
  { title: '企微状态', key: 'wecom_status', width: 110, render: row => h(NTag, { type: row.wecom_status ? 'success' : 'default', size: 'small' }, { default: () => row.wecom_status ? '正常' : '未同步' }) },
  { title: '业务身份', key: 'business_authorized', width: 120, render: row => row.business_authorized ? '已授权' : '未授权' },
  { title: '操作', key: 'actions', width: 130, render: row => h(NButton, { size: 'small', onClick: () => openPassword(row) }, { default: () => '重置密码' }) },
]

function detail(error, fallback) { return error.response?.data?.detail || fallback }
async function loadUsers() {
  loading.value = true
  errorMessage.value = ''
  try { users.value = (await getDeveloperUsers()).data || [] }
  catch (error) { errorMessage.value = detail(error, '账号列表加载失败') }
  finally { loading.value = false }
}
async function changeStatus(user, isActive) {
  try { const { data } = await updateDeveloperUserStatus(user.id, isActive); Object.assign(user, data); message.success('账号状态已更新') }
  catch (error) { errorMessage.value = detail(error, '账号状态更新失败'); await loadUsers() }
}
async function createUser() {
  if (!newUser.value.wecom_userid || !newUser.value.display_name || newUser.value.password.length < 6) { message.warning('请填写完整信息，密码至少 6 位'); return }
  saving.value = true
  try { await createDeveloperUser(newUser.value); message.success('账号已创建'); newUser.value = { wecom_userid: '', display_name: '', password: '' }; showCreate.value = false; await loadUsers() }
  catch (error) { errorMessage.value = detail(error, '账号创建失败') }
  finally { saving.value = false }
}
function openPassword(user) { passwordUserId.value = user.id; password.value = ''; showPassword.value = true }
async function savePassword() {
  if (password.value.length < 6) { message.warning('密码至少 6 位'); return }
  saving.value = true
  try { await resetDeveloperUserPassword(passwordUserId.value, password.value); message.success('密码已重置'); showPassword.value = false }
  catch (error) { errorMessage.value = detail(error, '密码重置失败') }
  finally { saving.value = false }
}
onMounted(loadUsers)
</script>

<style scoped>
.developer-users-page { display: grid; gap: 18px; color: #182334; }
.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 18px; }
.page-heading h1 { margin: 0; font-size: 28px; }
.page-heading p { margin: 8px 0 0; color: #6b7c95; font-size: 13px; }
:deep(.page-card) { border: 1px solid #e3eaf2; border-radius: 14px; }
@media (max-width: 680px) { .page-heading { align-items: flex-start; flex-direction: column; } }
</style>

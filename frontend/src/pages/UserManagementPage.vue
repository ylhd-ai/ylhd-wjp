<template>
  <section class="user-management-page">
    <PageScrollFrame>
    <template #fixed>
    <PageContext class="compact-page-context">

    <header class="page-heading">
      <div><h1>人员业务权限</h1><p>企微人员自动同步；角色、订单权限和流程节点由业务管理员维护。</p></div>
      <n-button :loading="loading" @click="runWithPreservedScroll(refreshAll)">立即核对通讯录</n-button>
    </header>
    </PageContext>
    </template>
    <n-alert v-if="handoverGaps.length" type="warning" :show-icon="true">
      <template #header>需要处理的人员交接</template>
      <div class="alert-content"><span>{{ handoverGaps.length }} 个流程节点因原处理人离职缺少有效处理人，新订单暂不能进入。</span><n-button size="small" type="warning" @click="openHandover(handoverGaps[0])">立即处理</n-button></div>
    </n-alert>
    <n-alert v-else-if="syncMessage" type="success" :show-icon="true">{{ syncMessage }}</n-alert>
    <n-alert v-if="errorMessage" type="error" :show-icon="true">{{ errorMessage }}</n-alert>
    <n-card :bordered="false" class="page-card">
      <n-tabs v-model:value="activeFilter" type="line">
        <n-tab-pane name="active" :tab="`在职人员 ${activeCount}`" />
        <n-tab-pane name="pending" :tab="`待授权 ${pendingCount}`" />
        <n-tab-pane name="disabled" :tab="`已停用 ${disabledCount}`" />
        <n-tab-pane name="all" :tab="`全部 ${users.length}`" />
      </n-tabs>
      <n-data-table :columns="columns" :data="filteredUsers" :pagination="false" :loading="loading" :scroll-x="980" />
    </n-card>
    <n-modal v-model:show="showEdit" preset="card" title="编辑业务权限" style="width: min(520px, calc(100vw - 32px))">
      <n-form v-if="editUser" label-placement="top">
        <n-form-item label="系统账号"><n-text>{{ editUser.wecom_userid }}</n-text></n-form-item>
        <n-form-item label="姓名"><n-text>{{ editUser.display_name }}</n-text></n-form-item>
        <n-form-item label="业务角色"><n-select v-model:value="editUser.role" :options="roleOptions" /></n-form-item>
        <n-form-item label="订单发起权限"><n-switch v-model:value="editUser.can_create_orders" /></n-form-item>
        <n-form-item label="账号状态"><n-tag :type="editUser.is_active && editUser.wecom_status ? 'success' : 'default'">{{ editUser.is_active && editUser.wecom_status ? '已启用' : '已停用（由企微同步）' }}</n-tag></n-form-item>
        <n-form-item label="部门"><n-select v-model:value="editUser.department_id" clearable :options="departmentOptions" /></n-form-item>
      </n-form>
      <template #footer><n-space justify="end"><n-button @click="showEdit = false">取消</n-button><n-button type="primary" :loading="saving" @click="saveUser">保存</n-button></n-space></template>
    </n-modal>
    <n-modal v-model:show="showHandover" preset="card" title="离职人员业务交接" style="width: min(560px, calc(100vw - 32px))">
      <n-alert type="warning" :show-icon="true" class="handover-alert">原处理人已离职；历史订单继续保留原操作记录，交接后仅影响新进入该节点的订单。</n-alert>
      <dl v-if="selectedGap" class="handover-summary"><dt>缺少处理人的节点</dt><dd>{{ selectedGap.stage_name }}</dd><dt>原处理人</dt><dd>{{ selectedGap.inactive_assignees.join('、') || '未找到有效处理人' }}</dd></dl>
      <n-form label-placement="top"><n-form-item label="接任处理人"><n-select v-model:value="replacementUserId" :options="replacementOptions" placeholder="请选择企微在职人员" /></n-form-item></n-form>
      <template #footer><n-space justify="end"><n-button @click="showHandover = false">取消</n-button><n-button type="primary" :loading="handoverSaving" @click="confirmHandover">确认交接</n-button></n-space></template>
    </n-modal>
  </PageScrollFrame>
  </section>
</template>

<script setup>
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { computed, h, onMounted, ref } from 'vue'
import { NAlert, NButton, NCard, NDataTable, NForm, NFormItem, NModal, NSelect, NSpace, NSwitch, NTabPane, NTabs, NTag, NText, useMessage } from 'naive-ui'
import { getAdminUsers, getDepartments, getWeComHandoverGaps, syncWeComUsers, updateAdminUser, updateWeComHandover } from '../api/config'
import { stageLabels } from '../utils/constants'
import { runWithPreservedScroll } from '../utils/scroll-position'

const message = useMessage()
const users = ref([])
const departments = ref([])
const handoverGaps = ref([])
const loading = ref(false)
const saving = ref(false)
const handoverSaving = ref(false)
const errorMessage = ref('')
const syncMessage = ref('')
const activeFilter = ref('active')
const showEdit = ref(false)
const editUser = ref(null)
const showHandover = ref(false)
const selectedGap = ref(null)
const replacementUserId = ref(null)
const roleOptions = [{ label: '业务管理员', value: 'admin' }, { label: '普通用户', value: 'user' }]
const departmentOptions = computed(() => departments.value.map(item => ({ label: item.name, value: item.id })))
const activeCount = computed(() => users.value.filter(user => user.is_active && user.wecom_status === 1).length)
const pendingCount = computed(() => users.value.filter(user => user.is_active && user.wecom_status === 1 && !user.can_create_orders).length)
const disabledCount = computed(() => users.value.filter(user => !user.is_active || user.wecom_status !== 1).length)
const filteredUsers = computed(() => users.value.filter(user => activeFilter.value === 'all' || activeFilter.value === 'active' && user.is_active && user.wecom_status === 1 || activeFilter.value === 'pending' && user.is_active && user.wecom_status === 1 && !user.can_create_orders || activeFilter.value === 'disabled' && (!user.is_active || user.wecom_status !== 1)))
const replacementOptions = computed(() => users.value.filter(user => user.is_active && user.wecom_status === 1).map(user => ({ label: `${user.display_name} · ${user.wecom_userid}`, value: user.id })))
const roleLabels = { admin: '业务管理员', user: '普通用户', viewer: '普通用户', approver: '普通用户' }
const columns = [
  { title: '人员', key: 'display_name', minWidth: 150, render: row => h('div', { class: 'person-cell' }, [h('strong', row.display_name), h('small', row.wecom_userid)]) },
  { title: '企微状态', key: 'wecom_status', width: 110, render: row => h(NTag, { type: row.wecom_status === 1 ? 'success' : 'error', size: 'small' }, { default: () => row.wecom_status === 1 ? '在职' : '已离职' }) },
  { title: '系统状态', key: 'is_active', width: 130, render: row => h(NTag, { type: row.is_active ? 'success' : 'default', size: 'small' }, { default: () => row.is_active ? '已启用' : '已停用' }) },
  { title: '业务角色', key: 'role', width: 130, render: row => roleLabels[row.role] || row.role },
  { title: '负责节点', key: 'assigned_stage_codes', minWidth: 220, render: row => (row.assigned_stage_codes || []).map(code => stageLabels[code] || code).join('、') || '（未分配）' },
  { title: '操作', key: 'actions', width: 150, fixed: 'right', render: row => h('div', { class: 'row-actions' }, [h(NButton, { size: 'small', onClick: () => openEdit(row) }, { default: () => '编辑' }), ...(row.wecom_status !== 1 && (row.assigned_stage_codes || []).length ? [h(NButton, { size: 'small', type: 'warning', onClick: () => openHandoverForUser(row) }, { default: () => '查看交接' })] : [])]) },
]
function detail(error, fallback) { return error.response?.data?.detail || fallback }
async function loadUsers() { users.value = (await getAdminUsers()).data || [] }
async function loadGaps() { handoverGaps.value = (await getWeComHandoverGaps()).data || [] }
async function loadPage() { loading.value = true; errorMessage.value = ''; try { await Promise.all([loadUsers(), loadGaps(), getDepartments().then(response => { departments.value = response.data || [] })]) } catch (error) { errorMessage.value = detail(error, '人员信息加载失败') } finally { loading.value = false } }
async function refreshAll() { loading.value = true; errorMessage.value = ''; syncMessage.value = ''; try { await syncWeComUsers(); await loadPage(); syncMessage.value = '通讯录核对完成，人员状态已更新。' } catch (error) { errorMessage.value = detail(error, '通讯录核对失败，请检查企微配置和网络连接。') } finally { loading.value = false } }
function openEdit(user) { editUser.value = { ...user, role: user.role === 'admin' ? 'admin' : 'user' }; showEdit.value = true }
async function saveUser() { saving.value = true; try { await updateAdminUser(editUser.value.id, { role: editUser.value.role, can_create_orders: editUser.value.can_create_orders, department_id: editUser.value.department_id ?? null }); message.success('业务权限已保存'); showEdit.value = false; await loadPage() } catch (error) { errorMessage.value = detail(error, '业务权限保存失败') } finally { saving.value = false } }
function openHandover(gap) { selectedGap.value = gap; replacementUserId.value = null; showHandover.value = true }
function openHandoverForUser(user) { openHandover(handoverGaps.value.find(gap => (user.assigned_stage_codes || []).includes(gap.stage_code)) || { stage_code: user.assigned_stage_codes[0], stage_name: stageLabels[user.assigned_stage_codes[0]] || user.assigned_stage_codes[0], inactive_assignees: [user.display_name] }) }
async function confirmHandover() { if (!selectedGap.value || !replacementUserId.value) { message.warning('请选择接任处理人'); return } handoverSaving.value = true; try { await updateWeComHandover(selectedGap.value.stage_code, replacementUserId.value); message.success('人员交接已完成，流程节点恢复正常'); showHandover.value = false; await loadPage() } catch (error) { errorMessage.value = detail(error, '人员交接失败') } finally { handoverSaving.value = false } }
onMounted(loadPage)
</script>

<style scoped>
.user-management-page { display: grid; gap: 18px; color: #182334; }
.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 18px; }
.page-heading h1 { margin: 0; font-size: 28px; }
.page-heading p { margin: 8px 0 0; color: #6b7c95; font-size: 13px; }
:deep(.page-card) { border: 1px solid #e3eaf2; border-radius: 14px;  }
.alert-content { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.handover-alert { margin-bottom: 16px; }
.handover-summary { display: grid; grid-template-columns: 130px 1fr; gap: 9px 14px; padding: 14px; margin: 0 0 18px; border-radius: 8px; background: #f7f9fc; font-size: 13px; }
.handover-summary dt { color: #6b7c95; }
.handover-summary dd { margin: 0; font-weight: 600; }
:deep(.person-cell) { display: grid; gap: 2px; }
:deep(.person-cell small) { color: #7c8ca3; font-size: 12px; }
:deep(.row-actions) { display: flex; gap: 8px; }
@media (max-width: 680px) { .page-heading, .alert-content { align-items: flex-start; flex-direction: column; } }
</style>

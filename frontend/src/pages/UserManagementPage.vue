<template>
  <n-card title="用户管理">
    <n-space vertical size="large">
      <n-button @click="syncUsers" :loading="syncing">同步企微用户</n-button>
      <OrderTable :columns="columns" :data="users" :pagination="false" :loading="loading" />
    </n-space>
    <n-modal v-model:show="showEdit" title="编辑用户">
      <n-card v-if="editUser" style="width:400px">
        <n-form-item label="角色"><n-select v-model:value="editUser.role" :options="roleOpts" /></n-form-item>
        <n-form-item label="负责节点"><n-select v-model:value="editUser.nodeIds" multiple :options="nodeOpts" /></n-form-item>
        <n-button type="primary" @click="saveUser">保存</n-button>
      </n-card>
    </n-modal>
  </n-card>
</template>
<script setup>
import { ref, h, onMounted } from 'vue'
import { NCard, NSpace, NButton, NModal, NFormItem, NSelect, useMessage } from 'naive-ui'
import OrderTable from '../components/OrderTable.vue'
import api from '../api/index'
const message = useMessage()
const users = ref([]); const loading = ref(false); const syncing = ref(false)
const showEdit = ref(false); const editUser = ref(null)
const roleOpts = [{ label: '管理员', value: 'admin' }, { label: '审批人', value: 'approver' }, { label: '观察者', value: 'viewer' }]
const nodeOpts = [1,2,3,4,5,6].map(i => ({ label: `节点 ${i}`, value: i }))
const columns = [
  { title: '企微UserID', key: 'wecom_userid', width: 140 },
  { title: '角色', key: 'role', width: 100 },
  { title: '操作', key: 'actions', width: 100, render(r) { return h(NButton, { size: 'small', onClick: () => openEdit(r) }, { default: () => '编辑' }) } }
]
async function fetch() { loading.value = true; try { const r = await api.get('/admin/users'); users.value = r.data } catch {} finally { loading.value = false } }
async function syncUsers() { syncing.value = true; try { await api.post('/admin/users/sync'); message.success('同步完成'); await fetch() } catch (e) { message.error('同步失败') } finally { syncing.value = false } }
function openEdit(user) { editUser.value = { ...user, nodeIds: user.node_ids || [] }; showEdit.value = true }
async function saveUser() {
  try { await api.put(`/admin/users/${editUser.value.id}`, editUser.value); message.success('已保存'); showEdit.value = false; await fetch() }
  catch (e) { message.error('保存失败') }
}
onMounted(fetch)
</script>

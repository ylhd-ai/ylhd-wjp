<template>
  <n-config-provider>
  <n-message-provider>
  <n-dialog-provider>
  <n-layout has-sider class="layout">
    <n-layout-sider bordered collapse-mode="width" :width="220">
      <n-menu :value="activeKey" :options="menuOptions" @update:value="handleMenu" />
    </n-layout-sider>
    <n-layout>
      <n-layout-header bordered class="header">
        <n-space align="center" justify="end">
          <n-text>{{ store.user?.name }} ({{ roleLabel }})</n-text>
          <n-button text @click="handleLogout">退出</n-button>
        </n-space>
      </n-layout-header>
      <n-layout-content class="content">
        <router-view />
      </n-layout-content>
    </n-layout>
  </n-layout>
  </n-dialog-provider>
  </n-message-provider>
  </n-config-provider>
</template>

<script setup>
import { computed, h } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NConfigProvider, NLayout, NLayoutSider, NLayoutHeader, NLayoutContent, NMenu, NButton, NText, NSpace, NMessageProvider, NDialogProvider } from 'naive-ui'
import { useUserStore } from '../stores/user'
import { useAuth } from '../hooks/useAuth'

const router = useRouter()
const route = useRoute()
const store = useUserStore()
const { doLogout } = useAuth()

const activeKey = computed(() => route.path)

const roleLabel = computed(() => {
  const m = { admin: '管理员', approver: '审批人', viewer: '观察者' }
  return m[store.role] || store.role
})

const menuOptions = computed(() => {
  const items = [
    { label: '数据全览', key: '/dashboard' },
    { label: '订单管理', key: '/orders' },
  ]
  if (store.isAdmin || store.role === 'viewer') {
    items.push({ label: '用户管理', key: '/users' })
  }
  if (store.isAdmin) {
    items.push({ label: '流程配置', key: '/workflow-config' })
  }
  if (store.isApprover || store.role === 'viewer') {
    items.push({ label: '我的审批', key: '/approval' })
    items.push({ label: '审批历史', key: '/approval-history' })
  }
  return items
})

function handleMenu(key) { router.push(key) }
function handleLogout() { doLogout(); router.push('/login') }
</script>

<style scoped>
.layout { height: 100vh; }
.header { height: 48px; display: flex; align-items: center; padding: 0 16px; }
.content { padding: 24px; }
</style>

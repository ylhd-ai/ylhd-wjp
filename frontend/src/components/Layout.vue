<template>
  <n-config-provider>
    <n-message-provider>
      <n-dialog-provider>
        <n-layout has-sider class="app-layout">
          <n-layout-sider bordered collapse-mode="width" :width="212" class="app-sider">
            <div class="brand-block">
              <div class="brand-title">工业智能审批系统</div>
              <div class="brand-subtitle"></div>
            </div>
            <n-menu :value="activeKey" :options="menuOptions" class="app-menu" @update:value="handleMenu" />
          </n-layout-sider>

          <n-layout class="app-main">
            <n-layout-header bordered class="app-header">
              <div>
                <div class="header-title">{{ pageTitle }}</div>
                <div class="header-subtitle">流程运行数据实时汇总</div>
              </div>
              <n-space align="center" :size="12">
                <div class="user-context">
                  <span class="user-name">{{ store.user?.name }}</span>
                  <span class="user-role">{{ roleLabel }}</span>
                </div>
                <n-button quaternary size="small" @click="handleLogout">退出</n-button>
              </n-space>
            </n-layout-header>
            <n-layout-content class="app-content">
              <router-view />
            </n-layout-content>
          </n-layout>
        </n-layout>
      </n-dialog-provider>
    </n-message-provider>
  </n-config-provider>
</template>

<script>
export function buildMenuOptions(store) {
  const role = store.role
  const isAdmin = role === 'admin'
  const canReview = role === 'approver' || role === 'viewer'
  const canCreateOrders = store.canCreateOrders === true || store.canCreateOrders?.value === true
  const items = [
    { label: '数据全览', key: '/dashboard' },
    { label: '订单管理', key: '/orders' },
  ]
  if (canCreateOrders) items.push({ label: '询案发起', key: '/orders/create' })
  if (!isAdmin && (role === 'viewer' || canCreateOrders)) {
    items.push({ label: '询案发起历史', key: '/orders/entry-history' })
  }
  if (isAdmin) {
    items.push({ label: '用户管理', key: '/users' })
    items.push({ label: '流程配置', key: '/workflow-config' })
  }
  if (canReview) {
    items.push({ label: '我的审批', key: '/approval' })
    items.push({ label: '审批历史', key: '/approval-history' })
    items.push({ label: '流转历史', key: '/transition-history' })
  }
  return items
}
</script>

<script setup>
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
  NConfigProvider, NLayout, NLayoutSider, NLayoutHeader, NLayoutContent,
  NMenu, NButton, NSpace, NMessageProvider, NDialogProvider,
} from 'naive-ui'
import { useUserStore } from '../stores/user'
import { useAuth } from '../hooks/useAuth'

const router = useRouter()
const route = useRoute()
const store = useUserStore()
const { doLogout } = useAuth()

const activeKey = computed(() => route.path)
const roleLabel = computed(() => ({ admin: '管理员', approver: '审批人', viewer: '观察者' }[store.role] || store.role))
const pageTitle = computed(() => ({
  '/dashboard': '数据全览',
  '/orders': '订单管理',
  '/orders/create': '询案发起',
  '/orders/entry-history': '询案发起历史',
  '/approval': '我的审批',
  '/approval-history': '审批历史',
  '/transition-history': '流转历史',
  '/users': '用户管理',
  '/workflow-config': '流程配置',
}[route.path] || '订单详情'))
const menuOptions = computed(() => buildMenuOptions(store))

function handleMenu(key) { router.push(key) }
function handleLogout() { doLogout(); router.push('/login') }
</script>

<style scoped>
.app-layout { height: 100vh; background: var(--ui-canvas); }
.app-sider { background: #fff; }
.brand-block { padding: 22px 20px 24px; border-bottom: 1px solid var(--ui-line); }
.brand-title { color: #166534; font-size: 16px; font-weight: 750; }
.brand-subtitle { color: #9ca3af; font-size: 11px; margin-top: 6px; }
.app-menu { padding: 12px 10px; }
.app-main { min-width: 0; }
.app-header { height: 68px; display: flex; align-items: center; justify-content: space-between; padding: 0 28px; background: #fff; }
.header-title { color: var(--ui-ink); font-size: 15px; font-weight: 700; }
.header-subtitle { color: var(--ui-muted); font-size: 11px; margin-top: 4px; }
.user-context { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.user-name { color: var(--ui-ink); font-weight: 650; }
.user-role { color: var(--ui-muted); }
.app-content { padding: 24px 28px 32px; overflow: auto; }
@media (max-width: 720px) {
  .app-header { padding: 0 16px; }
  .app-content { padding: 16px; }
  .user-role { display: none; }
}
</style>

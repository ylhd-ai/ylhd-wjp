<template>
  <n-config-provider>
    <n-message-provider>
      <n-dialog-provider>
        <n-layout has-sider class="app-layout">
          <n-layout-sider collapse-mode="width" :width="232" class="app-sider-dark">
            <div class="brand-block">
              <div class="brand-title">订单协同中心</div>
              <div class="brand-subtitle">流转 · 状态 · 协同</div>
            </div>
            <div class="nav-caption">业务导航</div>
            <n-menu :value="activeKey" :options="menuOptions" class="app-menu" @update:value="handleMenu" />
          </n-layout-sider>

          <n-layout class="app-main">
            <n-layout-header class="app-header-light">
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
    { label: '首页看板', key: '/dashboard' },
    { label: '订单列表', key: '/orders' },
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
.app-layout { height: 100vh; background: #f3f6fa; }
.app-sider-dark { background: #102235; color: #dbeafe; }
.brand-block { padding: 28px 24px 24px; border-bottom: 1px solid rgba(255,255,255,.1); }
.brand-title { color: #fff; font-size: 21px; font-weight: 800; letter-spacing: .3px; }
.brand-subtitle { color: #8fa4ba; font-size: 12px; margin-top: 7px; }
.nav-caption { padding: 18px 24px 4px; color: #8fa4ba; font-size: 11px; letter-spacing: .08em; }
.app-menu { padding: 8px 12px 18px; --n-item-text-color: #fff; --n-item-text-color-active: #fff; --n-item-icon-color: #dbeafe; --n-item-icon-color-active: #fff; --n-item-color-active: #155d63; --n-item-color-active-hover: #155d63; --n-item-color-hover: rgba(255,255,255,.1); }
:deep(.app-menu .n-menu-item-content) { min-height: 44px; margin: 6px 0; padding: 0 14px; border: 1px solid rgba(255,255,255,.08); border-radius: 9px; color: #fff !important; background: rgba(255,255,255,.035); }
:deep(.app-menu .n-menu-item-content-header) { color: #fff !important; font-weight: 600; }
:deep(.app-menu .n-menu-item-content:hover) { color: #fff !important; background: rgba(255,255,255,.12); border-color: rgba(255,255,255,.18); }
:deep(.app-menu .n-menu-item-content--selected) { color: #fff !important; background: #155d63 !important; border-color: #2b8990; box-shadow: inset 3px 0 0 #7ce1d1; }
:deep(.app-menu .n-menu-item-content__icon) { color: #dbeafe !important; }
.app-main { min-width: 0; }
.app-header-light { height: 70px; display: flex; align-items: center; justify-content: space-between; padding: 0 30px; background: #fff; border-bottom: 1px solid #e4eaf2; }
.header-title { color: var(--ui-ink); font-size: 15px; font-weight: 700; }
.header-subtitle { color: var(--ui-muted); font-size: 11px; margin-top: 4px; }
.user-context { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.user-name { color: var(--ui-ink); font-weight: 650; }
.user-role { color: var(--ui-muted); }
.app-content { padding: 28px 30px 36px; overflow: auto; }
@media (max-width: 720px) {
  .app-header { padding: 0 16px; }
  .app-content { padding: 16px; }
  .user-role { display: none; }
}
</style>

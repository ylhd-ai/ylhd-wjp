<template>
  <n-config-provider :locale="zhCN" :date-locale="dateZhCN">
    <n-message-provider>
      <n-dialog-provider>
        <n-layout has-sider class="app-layout">
          <n-layout-sider collapse-mode="width" :width="232" class="app-sider-dark">
            <div class="brand-block">
              <div class="brand-title">订单协同中心</div>
              <div class="brand-subtitle">流转 · 状态 · 协同</div>
            </div>
            <div class="nav-caption">系统导航</div>
            <n-menu :value="activeKey" :options="menuOptions" class="app-menu" @update:value="handleMenu" />
          </n-layout-sider>

          <n-layout class="app-main">
            <n-layout-header position="absolute" class="app-header-light">
              <div class="page-header-left">
                <n-button v-if="pageHeaderAction" secondary class="header-back-action" @click="pageHeaderAction.onClick">
                  {{ pageHeaderAction.label }}
                </n-button>
                <h1 v-if="pageHeaderTitle" class="page-header-title">{{ pageHeaderTitle }}</h1>
              </div>
              <n-space align="center" :size="12">
                <n-dropdown :options="userMenuOptions" @select="handleUserMenu">
                  <n-button quaternary class="user-menu-trigger" aria-label="用户菜单">
                    <span class="user-name">{{ store.user?.name || '当前用户' }}</span>
                  </n-button>
                </n-dropdown>
              </n-space>
            </n-layout-header>
            <n-layout-content class="app-content" content-class="app-content-scroll">
              <router-view />
            </n-layout-content>
          </n-layout>
        </n-layout>
      </n-dialog-provider>
    </n-message-provider>
  <n-modal v-model:show="showProfile">
    <n-card title="个人资料" closable style="width: 440px" @close="showProfile = false">
      <div class="profile-grid">
        <div><span>姓名</span><strong>{{ store.user?.name || '—' }}</strong></div>
        <div><span>企业微信账号</span><strong>{{ store.user?.wecom_userid || '—' }}</strong></div>
        <div><span>系统角色</span><strong>{{ roleLabel }}</strong></div>
        <div><span>询案发起权限</span><strong>{{ store.canCreateOrders ? '允许' : '不允许' }}</strong></div>
      </div>
      <n-space justify="end"><n-button @click="showProfile = false">关闭</n-button></n-space>
    </n-card>
  </n-modal>
  <n-modal v-model:show="showPassword">
    <n-card title="修改密码" closable style="width: 440px" @close="showPassword = false">
      <n-form class="password-form">
        <n-form-item label="旧密码" required>
          <n-input v-model:value="passwordForm.currentPassword" type="password" show-password-on="click" placeholder="请输入旧密码" />
        </n-form-item>
        <n-form-item label="新密码" required>
          <n-input v-model:value="passwordForm.newPassword" type="password" show-password-on="click" placeholder="至少 6 位" />
        </n-form-item>
        <n-form-item label="确认新密码" required>
          <n-input v-model:value="passwordForm.confirmPassword" type="password" show-password-on="click" placeholder="请再次输入新密码" />
        </n-form-item>
      </n-form>
      <n-space justify="end">
        <n-button @click="showPassword = false">取消</n-button>
        <n-button type="primary" :loading="passwordSaving" @click="savePassword">保存密码</n-button>
      </n-space>
    </n-card>
  </n-modal>
  <n-modal v-model:show="sessionReplacementVisible" :mask-closable="false" :close-on-esc="false" preset="dialog" type="warning" title="登录状态已失效">
    <p>该账号已在其他地方强制登录，当前页面已停止操作。</p>
    <template #action>
      <n-space justify="end">
        <n-button type="primary" @click="acknowledgeSessionReplacement">确认</n-button>
      </n-space>
    </template>
  </n-modal>
  </n-config-provider>
</template>

<script>
export function buildMenuOptions(store) {
  const role = store.role
  if (role === 'developer_admin') {
    return [
      { label: '系统状态', key: '/system-status' },
      { label: '账号管理', key: '/developer/users' },
      { label: 'ERP配置状态', key: '/developer/erp-config' },
      { label: 'MES配置状态', key: '/developer/mes-config' },
    ]
  }
  const isAdmin = role === 'admin'
  const canCreateOrders = store.canCreateOrders === true || store.canCreateOrders?.value === true
  const items = [
    { label: '首页看板', key: '/dashboard' },
    { label: '订单列表', key: '/orders' },
    { label: '个人待办', key: '/my-tasks' },
  ]
  if (canCreateOrders) items.push({ label: '询案发起', key: '/orders/create' })
  if (isAdmin) {
    items.push({
      label: '业务管理',
      key: 'admin-management',
      children: [
        { label: '人员业务权限', key: '/users' },
        { label: '流程配置', key: '/workflow-config' },
        { label: '时限与提醒', key: '/reminder-config' },
      ],
    })
  }
  return items
}
</script>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import {
  NConfigProvider, NLayout, NLayoutSider, NLayoutHeader, NLayoutContent,
  NMenu, NButton, NSpace, NDropdown, NModal, NCard, NForm, NFormItem, NInput,
  NMessageProvider, NDialogProvider, dateZhCN, zhCN, useMessage,
} from 'naive-ui'
import { useUserStore } from '../stores/user'
import { useAuth } from '../hooks/useAuth'
import { changePassword, getSessionStatus, touchSession } from '../api/auth'
import { getLayoutScrollContainer, restoreRouteScrollPosition, saveRouteScrollPosition } from '../utils/scroll-position'
import { pageHeaderAction } from '../utils/page-header-action'

const router = useRouter()
const route = useRoute()
const store = useUserStore()
const { doLogout } = useAuth()
const message = useMessage()
const showProfile = ref(false)
const showPassword = ref(false)
const sessionReplacementVisible = ref(false)
const passwordSaving = ref(false)
let sessionTimer = null
let sessionReplacementHandled = false
let logoutStarted = false
let lastActivityTouchAt = 0
let activityTouchInFlight = false
let pageScrollEventRoot = null
let stopScrollRestore = null
const passwordForm = reactive({ currentPassword: '', newPassword: '', confirmPassword: '' })

const activeKey = computed(() => route.path)
const pageHeaderTitles = {
  Dashboard: '订单流转总览',
  OrderList: '订单列表',
  PersonalTasks: '个人待办',
  OrderCreate: '询案发起',
  OrderDetail: '订单详情',
  UserManagement: '人员业务权限',
  WorkflowConfig: '流程节点配置',
  ReminderConfig: '时限与提醒',
  DeveloperUserManagement: '账号管理',
  DeveloperErpConfig: 'ERP 接入配置',
  DeveloperMesConfig: 'MES 配置状态',
  SystemStatus: '企业微信通讯录状态',
}
const pageHeaderTitle = computed(() => pageHeaderAction.value?.title || pageHeaderTitles[route.name] || '')
const roleLabel = computed(() => ({
  developer_admin: '开发者管理员',
  admin: '业务管理员',
  user: '普通用户',
  viewer: '普通用户',
  approver: '普通用户',
}[store.role] || store.role))
const menuOptions = computed(() => buildMenuOptions(store))
const userMenuOptions = [
  { label: '个人资料', key: 'profile' },
  { label: '修改密码', key: 'password' },
  { type: 'divider', key: 'divider' },
  { label: '退出登录', key: 'logout' },
]

function handleMenu(key) { router.push(key) }
function currentPageScrollContainer(event) {
  if (event?.target?.classList?.contains('page-scroll-frame__body')) return event.target
  return getLayoutScrollContainer()
}
function saveCurrentRouteScroll(event) {
  const container = currentPageScrollContainer(event)
  if (!container) return
  saveRouteScrollPosition(route.fullPath, { top: container.scrollTop, left: container.scrollLeft })
}
async function restoreCurrentRouteScroll() {
  await nextTick()
  stopScrollRestore?.()
  const container = getLayoutScrollContainer()
  stopScrollRestore = restoreRouteScrollPosition(route.fullPath, { container })
}
function openPassword() {
  passwordForm.currentPassword = ''
  passwordForm.newPassword = ''
  passwordForm.confirmPassword = ''
  showPassword.value = true
}
function handleUserMenu(key) {
  if (key === 'profile') showProfile.value = true
  if (key === 'password') openPassword()
  if (key === 'logout') handleLogout()
}
async function handleLogout() { logoutStarted = true; await doLogout(); router.push('/login') }
function handleSessionReplaced() {
  if (sessionReplacementHandled) return
  sessionReplacementHandled = true
  logoutStarted = true
  doLogout({ notifyServer: false })
  sessionReplacementVisible.value = true
}
function acknowledgeSessionReplacement() {
  sessionReplacementVisible.value = false
  router.push('/login')
}
async function checkSession() {
  if (!store.isLoggedIn || sessionReplacementHandled) return
  try {
    await getSessionStatus()
  } catch (error) {
    if (error.response?.data?.detail?.code === 'SESSION_REPLACED') handleSessionReplaced()
  }
}
async function handleActivity() {
  if (!store.isLoggedIn || sessionReplacementHandled || logoutStarted || activityTouchInFlight) return
  const now = Date.now()
  if (now - lastActivityTouchAt < 30000) return
  lastActivityTouchAt = now
  activityTouchInFlight = true
  try {
    const response = await touchSession()
    if (response.data?.token && !logoutStarted) store.setAuth(response.data.token)
  } catch {
    // The response interceptor handles an expired or replaced session.
  } finally {
    activityTouchInFlight = false
  }
}
onMounted(() => {
  pageScrollEventRoot = document.querySelector('.app-content-scroll')
  pageScrollEventRoot?.addEventListener('scroll', saveCurrentRouteScroll, { passive: true, capture: true })
  window.addEventListener('beforeunload', saveCurrentRouteScroll)
  restoreCurrentRouteScroll()
  window.addEventListener('session-replaced', handleSessionReplaced)
  window.addEventListener('pointerdown', handleActivity)
  window.addEventListener('keydown', handleActivity)
  window.addEventListener('scroll', handleActivity, true)
  window.addEventListener('touchstart', handleActivity)
  sessionTimer = window.setInterval(checkSession, 10000)
  checkSession()
})
watch(() => route.fullPath, () => {
  void restoreCurrentRouteScroll()
})

onUnmounted(() => {
  saveCurrentRouteScroll()
  stopScrollRestore?.()
  pageScrollEventRoot?.removeEventListener('scroll', saveCurrentRouteScroll, true)
  window.removeEventListener('beforeunload', saveCurrentRouteScroll)
  if (sessionTimer) window.clearInterval(sessionTimer)
  window.removeEventListener('session-replaced', handleSessionReplaced)
  window.removeEventListener('pointerdown', handleActivity)
  window.removeEventListener('keydown', handleActivity)
  window.removeEventListener('scroll', handleActivity, true)
  window.removeEventListener('touchstart', handleActivity)
})
async function savePassword() {
  if (!passwordForm.currentPassword) {
    message.error('请输入旧密码')
    return
  }
  if (passwordForm.newPassword.length < 6) {
    message.error('新密码至少需要 6 位')
    return
  }
  if (passwordForm.newPassword !== passwordForm.confirmPassword) {
    message.error('两次输入的密码不一致')
    return
  }
  passwordSaving.value = true
  try {
    await changePassword(passwordForm.currentPassword, passwordForm.newPassword)
    message.success('密码修改成功，请重新登录')
    showPassword.value = false
    handleLogout()
  } catch (error) {
    message.error(error.response?.data?.detail || '密码修改失败')
  } finally {
    passwordSaving.value = false
  }
}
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
.app-header-light { height: 58px; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 0 30px; background: #fff; border-bottom: 1px solid #e4eaf2; }
.page-header-left { display: flex; align-items: center; min-width: 0; gap: 12px; }
.page-header-title { margin: 0; overflow: hidden; color: #152642; text-overflow: ellipsis; white-space: nowrap; font-size: 18px; font-weight: 700; }
.header-back-action { color: #176bd0; border-color: #b8c7d9; border-radius: 999px; }
.user-menu-trigger { display: inline-flex; align-items: center; gap: 8px; padding: 5px 10px; border-radius: 8px; }
.user-context { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.user-name { color: var(--ui-ink); font-weight: 650; }
.profile-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 20px; }
.profile-grid > div { padding: 12px 14px; border-radius: 8px; background: #f7f9fc; }
.profile-grid span, .profile-grid strong { display: block; }
.profile-grid span { color: var(--ui-muted); font-size: 12px; margin-bottom: 5px; }
.profile-grid strong { color: var(--ui-ink); font-size: 14px; word-break: break-all; }
.password-form { margin-bottom: 20px; }
.app-content { height: calc(100vh - 58px); margin-top: 58px; flex: none; overflow: hidden; }
:deep(.app-content-scroll) { height: 100%; overflow: hidden; }
:deep(.app-content-scroll > *) { height: 100%; min-height: 0; }
@media (max-width: 720px) {
  .app-header-light { padding: 0 16px; }
  .app-content { height: calc(100vh - 58px); margin-top: 58px; }
  :deep(.app-content-scroll) { overflow: hidden; }
  .profile-grid { grid-template-columns: 1fr; }
}
</style>

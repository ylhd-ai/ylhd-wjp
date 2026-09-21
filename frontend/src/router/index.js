import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../stores/user'

const routes = [
  { path: '/login', name: 'Login', component: () => import('../pages/LoginPage.vue'), meta: { public: true } },
  { path: '/', component: () => import('../components/Layout.vue'),
    children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', name: 'Dashboard', component: () => import('../pages/DashboardPage.vue'), meta: { plane: 'business' } },
      { path: 'orders', name: 'OrderList', component: () => import('../pages/OrderListPage.vue'), meta: { plane: 'business' } },
      { path: 'orders/create', name: 'OrderCreate', component: () => import('../pages/OrderCreatePage.vue'), meta: { plane: 'business', canCreateOrders: true } },
      { path: 'orders/entry-history', name: 'EntryHistory', component: () => import('../pages/EntryHistoryPage.vue'), meta: { plane: 'business', entryHistory: true } },
      { path: 'orders/:id', name: 'OrderDetail', component: () => import('../pages/OrderDetailPage.vue'), props: true, meta: { plane: 'business' } },
      { path: 'users', name: 'UserManagement', component: () => import('../pages/UserManagementPage.vue'), meta: { plane: 'business', role: 'admin' } },
      { path: 'workflow-config', name: 'WorkflowConfig', component: () => import('../pages/WorkflowConfigPage.vue'), meta: { plane: 'business', role: 'admin' } },
      { path: 'reminder-config', name: 'ReminderConfig', component: () => import('../pages/ReminderConfigPage.vue'), meta: { plane: 'business', role: 'admin' } },
      { path: 'transition-history', name: 'TransitionHistory', component: () => import('../pages/TransitionHistoryPage.vue'), meta: { plane: 'business' } },
      { path: 'developer/users', name: 'DeveloperUserManagement', component: () => import('../pages/DeveloperUserManagementPage.vue'), meta: { role: 'developer_admin' } },
      { path: 'developer/erp-config', name: 'DeveloperErpConfig', component: () => import('../pages/ErpConfigPage.vue'), meta: { role: 'developer_admin' } },
      { path: 'system-status', name: 'SystemStatus', component: () => import('../pages/SystemStatusPage.vue'), meta: { role: 'developer_admin' } },
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

function homePath(store) {
  return store.role === 'developer_admin' ? '/system-status' : '/dashboard'
}

export function canAccessRoute(to, store) {
  const requiredRole = to.meta?.role
  if (requiredRole && store.role !== requiredRole) return false
  if (to.meta?.plane === 'business' && store.role === 'developer_admin') return false
  if (to.meta?.plane === 'technical' && store.role !== 'developer_admin') return false
  if (to.meta?.canCreateOrders) {
    return store.canCreateOrders === true || store.canCreateOrders?.value === true
  }
  if (to.meta?.entryHistory) {
    if (store.role === 'admin' || store.role === 'developer_admin') return false
    return ['user', 'viewer', 'approver'].includes(store.role)
      || store.canCreateOrders === true || store.canCreateOrders?.value === true
  }
  return true
}

router.beforeEach((to, from, next) => {
  const store = useUserStore()
  if (to.meta.public) return next()
  if (!store.isLoggedIn) return next('/login')
  if (!store.user) {
    store.fetchUser().finally(() => {
      if (!store.user && !to.meta.public) return next('/login')
      if (!canAccessRoute(to, store)) return next(homePath(store))
      next()
    })
    return
  }
  if (!canAccessRoute(to, store)) return next(homePath(store))
  next()
})

export default router
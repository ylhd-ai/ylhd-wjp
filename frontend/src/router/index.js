import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../stores/user'

const routes = [
  { path: '/login', name: 'Login', component: () => import('../pages/LoginPage.vue'), meta: { public: true } },
  { path: '/', component: () => import('../components/Layout.vue'),
    children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', name: 'Dashboard', component: () => import('../pages/DashboardPage.vue') },
      { path: 'orders', name: 'OrderList', component: () => import('../pages/OrderListPage.vue') },
      { path: 'orders/create', name: 'OrderCreate', component: () => import('../pages/OrderCreatePage.vue'), meta: { canCreateOrders: true } },
      { path: 'orders/entry-history', name: 'EntryHistory', component: () => import('../pages/EntryHistoryPage.vue'), meta: { entryHistory: true } },
      { path: 'orders/:id', name: 'OrderDetail', component: () => import('../pages/OrderDetailPage.vue'), props: true },
      { path: 'users', name: 'UserManagement', component: () => import('../pages/UserManagementPage.vue'), meta: { role: 'admin' } },
      { path: 'workflow-config', name: 'WorkflowConfig', component: () => import('../pages/WorkflowConfigPage.vue'), meta: { role: 'admin' } },
      { path: 'reminder-config', name: 'ReminderConfig', component: () => import('../pages/ReminderConfigPage.vue'), meta: { role: 'admin' } },
      { path: 'wecom-integration', name: 'WeComIntegration', component: () => import('../pages/WeComIntegrationPage.vue'), meta: { role: 'admin' } },
      { path: 'transition-history', name: 'TransitionHistory', component: () => import('../pages/TransitionHistoryPage.vue') },
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export function canAccessRoute(to, store) {
  const requiredRole = to.meta?.role
  if (requiredRole && store.role !== requiredRole) return false
  if (to.meta?.canCreateOrders) {
    return store.canCreateOrders === true || store.canCreateOrders?.value === true
  }
  if (to.meta?.entryHistory) {
    if (store.role === 'admin') return false
    return store.role === 'viewer' || store.canCreateOrders === true || store.canCreateOrders?.value === true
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
      if (!canAccessRoute(to, store)) return next('/dashboard')
      next()
    })
    return
  }
  if (!canAccessRoute(to, store)) return next('/dashboard')
  next()
})

export default router

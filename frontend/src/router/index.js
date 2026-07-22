import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../stores/user'

const routes = [
  { path: '/login', name: 'Login', component: () => import('../pages/LoginPage.vue'), meta: { public: true } },
  { path: '/', name: 'Layout', component: () => import('../components/Layout.vue'),
    children: [
      { path: '', redirect: '/dashboard' },
      { path: 'dashboard', name: 'Dashboard', component: () => import('../pages/DashboardPage.vue') },
      { path: 'orders', name: 'OrderList', component: () => import('../pages/OrderListPage.vue') },
      { path: 'orders/:id', name: 'OrderDetail', component: () => import('../pages/OrderDetailPage.vue'), props: true },
      { path: 'approval', name: 'Approval', component: () => import('../pages/ApprovalPage.vue'), meta: { role: 'approver' } },
      { path: 'users', name: 'UserManagement', component: () => import('../pages/UserManagementPage.vue'), meta: { role: 'admin' } },
      { path: 'workflow-config', name: 'WorkflowConfig', component: () => import('../pages/WorkflowConfigPage.vue'), meta: { role: 'admin' } },
      { path: 'approval-history', name: 'ApprovalHistory', component: () => import('../pages/ApprovalHistoryPage.vue'), meta: { role: 'approver' } },
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to, from, next) => {
  const store = useUserStore()
  if (to.meta.public) return next()
  if (!store.isLoggedIn) return next('/login')
  if (!store.user) {
    store.fetchUser().finally(() => {
      if (!store.user && !to.meta.public) return next('/login')
      if (to.meta.role === 'approver' && store.role === 'viewer') return next('/dashboard')
      next()
    })
    return
  }
  if (to.meta.role === 'approver' && store.role === 'viewer') return next('/dashboard')
  next()
})

export default router
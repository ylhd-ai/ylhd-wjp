import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { getMe } from '../api/auth'

export const useUserStore = defineStore('user', () => {
  const user = ref(null)
  const token = ref(sessionStorage.getItem('token') || '')

  const isLoggedIn = computed(() => !!token.value)
  const role = computed(() => user.value?.role || '')
  const isAdmin = computed(() => role.value === 'admin')
  const isViewer = computed(() => role.value === 'viewer')
  const canCreateOrders = computed(() => user.value?.can_create_orders === true)

  function setAuth(t) {
    token.value = t
    sessionStorage.setItem('token', t)
  }

  function clearAuth() {
    token.value = ''
    user.value = null
    sessionStorage.removeItem('token')
  }

  async function fetchUser() {
    try {
      const res = await getMe()
      user.value = res.data
    } catch {
      clearAuth()
    }
  }

  return { user, token, isLoggedIn, role, isAdmin, isViewer, canCreateOrders, setAuth, clearAuth, fetchUser }
})

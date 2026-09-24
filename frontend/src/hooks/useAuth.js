import { useUserStore } from '../stores/user'
import { login as loginApi, logout as logoutApi } from '../api/auth'

export function useAuth() {
  const store = useUserStore()

  async function doLogin(wecomUserid, password, force = false) {
    const res = await loginApi(wecomUserid, password, force)
    store.setAuth(res.data.token)
    store.user = res.data.user
    return res.data
  }

  function isActiveSessionConflict(error) {
    return error?.response?.status === 409 && error.response?.data?.detail?.code === 'ACTIVE_SESSION_EXISTS'
  }

  async function doLogout({ notifyServer = true } = {}) {
    if (notifyServer && store.isLoggedIn) {
      try {
        await logoutApi()
      } catch {
        // Always clear the local credential even if the server is unavailable.
      }
    }
    store.clearAuth()
  }

  return { doLogin, doLogout, isActiveSessionConflict }
}

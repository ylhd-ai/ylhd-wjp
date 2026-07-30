import { useUserStore } from '../stores/user'
import { login as loginApi } from '../api/auth'

export function useAuth() {
  const store = useUserStore()

  async function doLogin(wecomUserid, password) {
    const res = await loginApi(wecomUserid, password)
    store.setAuth(res.data.token)
    store.user = res.data.user
    return res.data
  }

  function doLogout() {
    store.clearAuth()
  }

  return { doLogin, doLogout }
}

import axios from 'axios'
import router from '../router'

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
})

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const code = error.response?.data?.detail?.code
      sessionStorage.removeItem('token')
      if (code === 'SESSION_REPLACED') {
        window.dispatchEvent(new CustomEvent('session-replaced'))
        return Promise.reject(error)
      }
      router.push('/login')
    }
    return Promise.reject(error)
  }
)

export default api

import api from './index'

export const getDeveloperUsers = () => api.get('/developer/users')
export const createDeveloperUser = data => api.post('/developer/users', data)
export const updateDeveloperUserStatus = (id, isActive) => api.put(`/developer/users/${id}/status`, { is_active: isActive })
export const resetDeveloperUserPassword = (id, password) => api.put(`/developer/users/${id}/password`, { password })
export const getDeveloperErpConfig = () => api.get('/developer/erp/config')
export const updateDeveloperErpConfig = data => api.put('/developer/erp/config', data)
export const getSystemHealth = () => api.get('/health')
export const getWeComStatus = () => api.get('/developer/wecom/status')
export const syncDeveloperWeComUsers = () => api.post('/developer/users/sync')
export const getDeveloperMesConfig = () => api.get('/developer/mes/config')
export const updateDeveloperMesConfig = data => api.put('/developer/mes/config', data)

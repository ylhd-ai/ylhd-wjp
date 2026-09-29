import api from './index'

// Users (admin)
export function getAdminUsers() { return api.get('/admin/users') }
export function updateAdminUser(id, data) { return api.put('/admin/users/' + id, data) }
export const syncWeComUsers = () => api.post('/admin/wecom/sync-users')
export const getWeComHandoverGaps = () => api.get('/admin/wecom/handover-gaps')
export const updateWeComHandover = (stageCode, replacementUserId) => api.post(`/admin/wecom/handover/${stageCode}`, { replacement_user_id: replacementUserId })
// Node-level workflow configuration. Each update takes effect immediately.
export const getStageConfigs = () => api.get('/admin/config/stages')
export const updateStageConfig = (stageCode, body) => api.put(`/admin/config/stages/${stageCode}`, body)

// SLA and reminder configuration
export const getSlaRules = () => api.get('/admin/sla-rules')
export const updateSlaRule = (stageCode, body) => api.put(`/admin/sla-rules/${stageCode}`, body)
export const getReminderEscalationSettings = () => api.get('/admin/reminder-escalation-settings')
export const updateReminderEscalationSettings = body => api.put('/admin/reminder-escalation-settings', body)
export const getReminderLogs = params => api.get('/admin/reminder-logs', { params })

// Working calendar and holiday maintenance
export const getWorkCalendars = () => api.get('/admin/work-calendars')
export const createWorkCalendar = body => api.post('/admin/work-calendars', body)
export const updateWorkCalendar = (id, body) => api.put(`/admin/work-calendars/${id}`, body)
export const getCalendarExceptions = id => api.get(`/admin/work-calendars/${id}/exceptions`)
export const createCalendarException = (id, body) => api.post(`/admin/work-calendars/${id}/exceptions`, body)
export const deleteCalendarException = (calendarId, exceptionId) => api.delete(`/admin/work-calendars/${calendarId}/exceptions/${exceptionId}`)
export const getDepartments = () => api.get('/admin/work-calendars/departments')
export const createDepartment = body => api.post('/admin/work-calendars/departments', body)
export const updateDepartment = (id, body) => api.put(`/admin/work-calendars/departments/${id}`, body)
export const updateCalendarException = (calendarId, exceptionId, body) => api.put(`/admin/work-calendars/${calendarId}/exceptions/${exceptionId}`, body)
export const batchCalendarExceptions = (id, body) => api.post(`/admin/work-calendars/${id}/exceptions/batch`, body)
export const importCalendarExceptions = (id, file) => { const form = new FormData(); form.append('file', file); return api.post(`/admin/work-calendars/${id}/exceptions/import`, form, { headers: { 'Content-Type': 'multipart/form-data' } }) }

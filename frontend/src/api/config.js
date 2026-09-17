import api from './index'

// Transitions
export function getTransitions() { return api.get('/admin/config/transitions') }
export function addTransition(data) { return api.post('/admin/config/transitions', data) }
export function deleteTransition(id) { return api.delete('/admin/config/transitions/' + id) }

// Users (admin)
export function getAdminUsers() { return api.get('/admin/users') }
export function updateAdminUser(id, data) { return api.put('/admin/users/' + id, data) }
export function resetAdminUserPassword(id, password) {
  return api.put('/admin/users/' + id + '/password', { password })
}
export function syncUsers() { return api.post('/admin/users/sync') }
export function getStageAssignees() { return api.get('/admin/config/stage-assignees') }
export function updateStageAssignees(stageCode, userIds) {
  return api.put(`/admin/config/stage-assignees/${stageCode}`, { user_ids: userIds })
}

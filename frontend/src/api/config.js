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

// Multi-level approval (Phase 3 + Phase 4.2 versioning)
export function getNodeTree(includeHistory = false) {
  return api.get('/admin/config/node-tree', { params: includeHistory ? { include_history: true } : {} })
}
export function createNodeLevel(data) { return api.post('/admin/config/node-levels', data) }
export function editNodeLevel(id, data) {
  // Phase 4.2: editing a level creates a new version (the old version is preserved)
  return api.post(`/admin/config/node-levels/${id}/edit`, data)
}
export function getLevelHistory(id) {
  return api.get(`/admin/config/node-levels/${id}/history`)
}
export function editNode(nodeId, data) {
  // Phase 5: edit an entire node as one atomic transaction.
  // data: { levels: [{ level_id, level_order, name, approval_mode, required_count, approver_user_ids }] }
  return api.post(`/admin/config/nodes/${nodeId}/edit`, data)
}
export function revertLevel(id, fromVersion) {
  return api.post(`/admin/config/node-levels/${id}/revert`, { from_version: fromVersion })
}

// Phase 6: node-level history (snapshot per node publish version)
export function getNodeHistory(nodeId) {
  return api.get(`/admin/config/nodes/${nodeId}/history`)
}
export function revertNode(nodeId, fromVersion) {
  return api.post(`/admin/config/nodes/${nodeId}/revert`, { from_version: fromVersion })
}
export function deleteNodeLevel(id) { return api.delete('/admin/config/node-levels/' + id) }
export function addLevelApprovers(id, userIds) {
  return api.post(`/admin/config/node-levels/${id}/approvers`, { user_ids: userIds })
}
export function removeLevelApprover(levelId, userId) {
  return api.delete(`/admin/config/node-levels/${levelId}/approvers/${userId}`)
}
export function reorderNodeLevel(levelId, newOrder) {
  return api.post('/admin/config/node-levels/reorder', {
    level_id: levelId,
    new_level_order: newOrder,
  })
}

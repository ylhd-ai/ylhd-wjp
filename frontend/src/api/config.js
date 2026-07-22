import api from './index'

// Transitions
export function getTransitions() { return api.get('/admin/config/transitions') }
export function addTransition(data) { return api.post('/admin/config/transitions', data) }
export function deleteTransition(id) { return api.delete('/admin/config/transitions/' + id) }

// Node Approvers
export function getNodeApprovers() { return api.get('/admin/config/node-approvers') }
export function addNodeApprover(data) { return api.post('/admin/config/node-approvers', data) }
export function updateNodeApprover(id, data) { return api.put('/admin/config/node-approvers/' + id, data) }
export function deleteNodeApprover(id) { return api.delete('/admin/config/node-approvers/' + id) }

// Users (admin)
export function getAdminUsers() { return api.get('/admin/users') }
export function updateAdminUser(id, data) { return api.put('/admin/users/' + id, data) }
export function syncUsers() { return api.post('/admin/users/sync') }

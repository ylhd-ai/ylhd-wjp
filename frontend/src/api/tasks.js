import api from './index'

export function getPersonalTasks(params = {}) { return api.get('/tasks', { params }) }
export function createManualTask(data) { return api.post('/tasks/manual', data) }
export function updateManualTask(id, data) { return api.patch(`/tasks/manual/${id}`, data) }
export function completeManualTask(id) { return api.post(`/tasks/manual/${id}/complete`) }
export function deleteManualTask(id) { return api.delete(`/tasks/manual/${id}`) }

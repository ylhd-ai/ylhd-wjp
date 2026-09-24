import api from './index'

export function login(wecomUserid, password, force = false) {
  return api.post('/auth/login', { wecom_userid: wecomUserid, password, force })
}

export function getMe() {
  return api.get('/auth/me')
}

export function getSessionStatus() {
  return api.get('/auth/session-status')
}

export function touchSession() {
  return api.post('/auth/session-touch')
}

export function logout() {
  return api.post('/auth/logout')
}

export function changePassword(currentPassword, newPassword) {
  return api.put('/auth/password', {
    current_password: currentPassword,
    new_password: newPassword,
  })
}

import api from './index'

export function login(wecomUserid, password) {
  return api.post('/auth/login', { wecom_userid: wecomUserid, password })
}

export function getMe() {
  return api.get('/auth/me')
}

export function changePassword(currentPassword, newPassword) {
  return api.put('/auth/password', {
    current_password: currentPassword,
    new_password: newPassword,
  })
}

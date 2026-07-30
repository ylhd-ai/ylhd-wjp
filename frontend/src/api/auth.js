import api from './index'

export function login(wecomUserid, password) {
  return api.post('/auth/login', { wecom_userid: wecomUserid, password })
}

export function getMe() {
  return api.get('/auth/me')
}

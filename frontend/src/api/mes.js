import api from './index'

export function getMesDetail(orderId) {
  return api.get(`/orders/${orderId}/mes/detail`)
}

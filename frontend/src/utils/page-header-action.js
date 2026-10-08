import { readonly, ref } from 'vue'

const activeAction = ref(null)

export const pageHeaderAction = readonly(activeAction)

export function setPageHeaderAction(owner, action) {
  activeAction.value = { owner, ...action }
}

export function clearPageHeaderAction(owner) {
  if (activeAction.value?.owner === owner) activeAction.value = null
}

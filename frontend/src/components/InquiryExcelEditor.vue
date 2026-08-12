<template>
  <div class="editor-shell">
    <n-spin :show="loading">
      <div ref="editorEl" class="editor-host" />
    </n-spin>
  </div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { NSpin } from 'naive-ui'
import api from '../api/index'

const props = defineProps({ orderId: [String, Number], fileId: [String, Number] })
const editorEl = ref(null)
const loading = ref(true)
let editor

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[data-onlyoffice-src="${src}"]`)
    if (existing) { existing.addEventListener('load', resolve, { once: true }); resolve(); return }
    const script = document.createElement('script')
    script.src = src
    script.dataset.onlyofficeSrc = src
    script.onload = resolve
    script.onerror = reject
    document.head.appendChild(script)
  })
}

onMounted(async () => {
  try {
    const response = await api.get(`/orders/${props.orderId}/files/${props.fileId}/editor-config`)
    const { document_server_url: serverUrl, config } = response.data
    await loadScript(`${serverUrl}/web-apps/apps/api/documents/api.js`)
    editor = new window.DocsAPI.DocEditor(editorEl.value, config)
  } finally { loading.value = false }
})

onBeforeUnmount(() => editor?.destroyEditor?.())
</script>

<style scoped>
.editor-shell { height: 72vh; min-height: 560px; }
.editor-host { width: 100%; height: 100%; }
</style>

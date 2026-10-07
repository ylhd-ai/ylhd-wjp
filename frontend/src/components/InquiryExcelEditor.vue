<template>
  <div class="editor-shell">
    <n-spin :show="loading">
      <n-alert v-if="errorMessage" type="error" title="在线编辑无法打开" class="editor-error">
        {{ errorMessage }}
        <template #action><n-button size="small" @click="initialize">重试</n-button></template>
      </n-alert>
      <div v-else :id="placeholderId" class="editor-host" />
    </n-spin>
  </div>
</template>

<script>
export function editorErrorMessage(error) {
  if (String(error?.message || '').includes('DocsAPI')) return 'OnlyOffice 编辑器未成功加载，请确认文档服务可用后重试。'
  return '在线编辑器初始化失败，请重试；如持续失败，请联系管理员检查 OnlyOffice 服务。'
}

export function editorPlaceholderId(orderId, fileId) {
  return `onlyoffice-editor-${orderId}-${fileId}`
}

export function createDocEditor(DocsAPI, placeholderId, config) {
  return new DocsAPI.DocEditor(placeholderId, config)
}

export function editorSaveMessage(isSaving) {
  return isSaving ? '正在等待 OnlyOffice 保存完成，请勿关闭页面。' : ''
}
</script>

<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { NAlert, NButton, NSpin } from 'naive-ui'
import api from '../api/index'

const props = defineProps({ orderId: [String, Number], fileId: [String, Number], readOnly: Boolean, versionId: [String, Number] })
const emit = defineEmits(['close-requested'])
const loading = ref(false)
const errorMessage = ref('')
const placeholderId = editorPlaceholderId(props.orderId, props.fileId)
let editor

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[data-onlyoffice-src="${src}"]`)
    if (existing) {
      if (window.DocsAPI) return resolve()
      existing.addEventListener('load', () => resolve(), { once: true })
      existing.addEventListener('error', () => reject(new Error('OnlyOffice script failed')), { once: true })
      return
    }
    const script = document.createElement('script')
    script.src = src
    script.dataset.onlyofficeSrc = src
    script.onload = resolve
    script.onerror = () => reject(new Error('OnlyOffice script failed'))
    document.head.appendChild(script)
  })
}

async function initialize() {
  editor?.destroyEditor?.()
  editor = null
  loading.value = true
  errorMessage.value = ''
  try {
    const endpoint = props.readOnly ? `/orders/${props.orderId}/history-view/files/${props.fileId}/viewer-config` : `/orders/${props.orderId}/files/${props.fileId}/editor-config`
    const response = await api.get(endpoint, { params: props.readOnly && props.versionId ? { version_id: props.versionId } : undefined })
    const { document_server_url: serverUrl, config } = response.data
    if (!serverUrl || !config) throw new Error('editor config missing')
    await loadScript(`${serverUrl}/web-apps/apps/api/documents/api.js`)
    if (!window.DocsAPI?.DocEditor) throw new Error('DocsAPI unavailable')
    editor = createDocEditor(window.DocsAPI, placeholderId, {
      ...config,
      events: {
        ...(config.events || {}),
        onRequestClose: () => emit('close-requested'),
      },
    })
  } catch (error) {
    errorMessage.value = editorErrorMessage(error)
  } finally { loading.value = false }
}

function requestClose() {
  if (typeof editor?.requestClose === 'function') {
    editor.requestClose()
    return
  }
  emit('close-requested')
}

defineExpose({ requestClose })

onMounted(initialize)
onBeforeUnmount(() => editor?.destroyEditor?.())
</script>

<style scoped>
.editor-shell { height: 72vh; min-height: 560px; }
.editor-shell :deep(.n-spin-container) { height: 100%; }
.editor-shell :deep(.n-spin-content) { height: 100%; }
.editor-host { width: 100%; height: 100%; }
.editor-error { margin: 24px; }
</style>

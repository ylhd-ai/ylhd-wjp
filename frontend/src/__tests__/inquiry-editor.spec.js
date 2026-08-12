import { describe, expect, it, vi } from 'vitest'
import { createDocEditor, editorErrorMessage, editorPlaceholderId, editorSaveMessage } from '../components/InquiryExcelEditor.vue'
import editorSource from '../components/InquiryExcelEditor.vue?raw'
import orderDetailSource from '../pages/OrderDetailPage.vue?raw'
import nginxConfig from '../../nginx.conf?raw'

describe('InquiryExcelEditor', () => {
  it('shows a useful error when OnlyOffice does not expose DocsAPI', () => {
    expect(editorErrorMessage(new Error('DocsAPI unavailable'))).toContain('OnlyOffice 编辑器未成功加载')
  })

  it('uses the editor container id when creating an OnlyOffice editor', () => {
    const DocEditor = vi.fn()
    const placeholderId = editorPlaceholderId(42, 4)
    const config = { documentType: 'cell' }

    createDocEditor({ DocEditor }, placeholderId, config)

    expect(DocEditor).toHaveBeenCalledWith('onlyoffice-editor-42-4', config)
  })

  it('explains that a closed editor is still saving before workflow can continue', () => {
    expect(editorSaveMessage(true)).toContain('等待 OnlyOffice 保存完成')
    expect(editorSaveMessage(false)).toBe('')
  })

  it('disables material workflow while the editor is open or its save is pending', () => {
    expect(orderDetailSource).toContain(':disabled="editorIsOpen || editorSaving"')
    expect(orderDetailSource).toContain('await waitForEditorSave()')
  })

  it('gives the OnlyOffice iframe a non-zero height through the spinner container', () => {
    expect(editorSource).toContain('.editor-shell :deep(.n-spin-container) { height: 100%; }')
    expect(editorSource).toContain('.editor-shell :deep(.n-spin-content) { height: 100%; }')
  })

  it('proxies OnlyOffice cache files instead of returning the SPA page', () => {
    expect(nginxConfig).toContain('location /cache/ {')
    expect(nginxConfig).toContain('proxy_pass http://onlyoffice;')
  })
})

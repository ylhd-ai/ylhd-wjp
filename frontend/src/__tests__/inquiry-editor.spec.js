import { describe, expect, it, vi } from 'vitest'
import { createDocEditor, editorErrorMessage, editorPlaceholderId, editorSaveMessage } from '../components/InquiryExcelEditor.vue'
import editorSource from '../components/InquiryExcelEditor.vue?raw'
import orderDetailSource from '../pages/OrderDetailPage.vue?raw'
import nginxConfig from '../../nginx.conf?raw'

describe('inquiry file collaboration', () => {
  it('creates the OnlyOffice editor in the expected container', () => {
    const DocEditor = vi.fn(); createDocEditor({ DocEditor }, editorPlaceholderId(42, 4), { documentType: 'cell' })
    expect(DocEditor).toHaveBeenCalledWith('onlyoffice-editor-42-4', { documentType: 'cell' })
  })
  it('keeps useful editor status messages', () => {
    expect(editorErrorMessage(new Error('DocsAPI unavailable'))).toContain('OnlyOffice')
    expect(editorSaveMessage(true)).not.toBe('')
  })
  it('shows files and editing only before the ERP boundary', () => {
    expect(orderDetailSource).toContain('v-if="isMaterialStage"')
    expect(orderDetailSource).toContain('InquiryExcelEditor')
    expect(orderDetailSource).toContain('完成并流转')
    expect(orderDetailSource).toContain('资料汇总')
  })
  it('provides a project number editor on the project supplement stage', () => {
    expect(orderDetailSource).toContain('project_form_supplement')
    expect(orderDetailSource).toContain('updateProjectNo')
    expect(orderDetailSource).toContain('projectNoDraft')
    expect(orderDetailSource).toContain('保存立项号')
  })
  it('keeps the order-list return action at the top', () => {
    expect(orderDetailSource).toContain('返回订单列表')
    expect(orderDetailSource.indexOf('返回订单列表')).toBeLessThan(orderDetailSource.indexOf('detail-hero'))
  })
  it('keeps editor height and OnlyOffice cache proxying', () => {
    expect(editorSource).toContain('.editor-shell :deep(.n-spin-container) { height: 100%; }')
    expect(nginxConfig).toContain('location /cache/ {')
  })
  it('requests a safe editor close so OnlyOffice can finish saving before unmount', () => {
    expect(editorSource).toContain('requestClose')
    expect(editorSource).toContain("close-requested")
    expect(orderDetailSource).toContain('@close="requestEditorClose"')
    expect(orderDetailSource).toContain('@close-requested="waitForEditorSaved"')
    expect(orderDetailSource).toContain('getInquiryEditorSessions')
    expect(orderDetailSource).toContain('文件仍在保存，请稍后再关闭编辑器')
    expect(orderDetailSource).toContain(':close-on-esc="false"')
  })
})
  it('keeps ERP synchronization automatic in the detail view', () => {
    expect(orderDetailSource).toContain('onBeforeUnmount')
    expect(orderDetailSource).toContain('setInterval')
    expect(orderDetailSource).toContain('\u540e\u53f0\u81ea\u52a8\u540c\u6b65\u4e2d')
    expect(orderDetailSource).toContain("userStore.role === 'admin'")
    expect(orderDetailSource).toContain('erpDetail.last_error')
    expect(orderDetailSource).toContain('erp-sync-monitor')
    expect(orderDetailSource).toContain('erpPollCountdown')
    expect(orderDetailSource).toContain('erpSpinner')
    expect(orderDetailSource).toContain('erpLastSyncLabel')
  })

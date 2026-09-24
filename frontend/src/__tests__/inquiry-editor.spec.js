import { describe, expect, it, vi } from 'vitest'
import { createDocEditor, editorErrorMessage, editorPlaceholderId, editorSaveMessage } from '../components/InquiryExcelEditor.vue'
import editorSource from '../components/InquiryExcelEditor.vue?raw'
import orderDetailSource from '../pages/OrderDetailPage.vue?raw'
import nginxConfig from '../../nginx.conf?raw'
import ordersSource from '../api/orders.js?raw'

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
  it('requires confirmation before deleting a file', () => {
    expect(orderDetailSource).toContain('@click="confirmRemoveFile(entry.file)"')
    expect(orderDetailSource).toContain("title: '确认删除资料'")
    expect(orderDetailSource).toContain("positiveText: '确认删除'")
    expect(orderDetailSource).toContain("negativeText: '取消'")
    expect(orderDetailSource).toContain('onPositiveClick: () => removeFile(file.id)')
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
  it('closes the editor first and blocks flow actions while the save finishes', () => {
    expect(editorSource).toContain('requestClose')
    expect(editorSource).toContain("close-requested")
    expect(orderDetailSource).toContain('@close="requestEditorClose"')
    expect(orderDetailSource).toContain('@close-requested="handleEditorCloseRequested"')
    expect(orderDetailSource).toContain('getInquiryEditorSessions')
    expect(orderDetailSource).toContain('正在保存在线编辑文件，请稍候，保存完成后才能提交。')
    expect(orderDetailSource).toContain('editorSaveBlocked')
    expect(orderDetailSource).toContain('showEditor.value = false')
    expect(orderDetailSource).toContain('editorSaveBlocked || !completeTarget')
    expect(orderDetailSource).toContain('if (editorSaveBlocked.value) return')
    expect(orderDetailSource).toContain(':close-on-esc="false"')
  })
  it('supports folder upload and downloading all inquiry files', () => {
    expect(orderDetailSource).toContain('上传文件夹')
    expect(orderDetailSource).toContain('webkitdirectory')
    expect(orderDetailSource).toContain('webkitRelativePath')
    expect(orderDetailSource).toContain('downloadAllInquiryFiles')
    expect(orderDetailSource).toContain('下载全部资料')
    expect(ordersSource).toContain('downloadAllInquiryFiles')
  })
  it('按文件夹浏览资料并支持返回上级', () => {
    expect(orderDetailSource).toContain("import { buildDirectoryEntries } from '../utils/inquiry-file-browser'")
    expect(orderDetailSource).toContain('currentFilePath')
    expect(orderDetailSource).toContain('openFileFolder')
    expect(orderDetailSource).toContain('返回上级')
    expect(orderDetailSource).toContain('file-breadcrumb')
    expect(orderDetailSource).toContain('dblclick="openFileFolder(folder)"')
  })
})
  it('keeps ERP synchronization automatic in the detail view', () => {
    expect(orderDetailSource).not.toContain('onBeforeUnmount')
    expect(orderDetailSource).not.toContain('setInterval')
    expect(orderDetailSource).toContain('\u540e\u53f0\u81ea\u52a8\u540c\u6b65\u4e2d')
    expect(orderDetailSource).toContain("userStore.role === 'admin'")
    expect(orderDetailSource).toContain('erpDetail.last_error')
    expect(orderDetailSource).toContain('erp-sync-monitor')
    expect(orderDetailSource).toContain('正在同步 ERP 数据')
    expect(orderDetailSource).not.toContain('erpPollCountdown')
    expect(orderDetailSource).toContain('erpSpinner')
    expect(orderDetailSource).toContain('erpLastSyncLabel')
  })

import { describe, expect, it } from 'vitest'
import { editorErrorMessage } from '../components/InquiryExcelEditor.vue'

describe('InquiryExcelEditor', () => {
  it('shows a useful error when OnlyOffice does not expose DocsAPI', () => {
    expect(editorErrorMessage(new Error('DocsAPI unavailable'))).toContain('OnlyOffice 编辑器未成功加载')
  })
})

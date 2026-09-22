import { describe, expect, it } from 'vitest'
import { buildInquiryUploadBatches, inspectInquiryUploadFiles } from '../utils/inquiry-upload'
import ordersApiSource from '../api/orders.js?raw'
import orderDetailSource from '../pages/OrderDetailPage.vue?raw'

function file(name, size = 1) {
  return { name, size, webkitRelativePath: `资料/${name}` }
}

describe('inquiry folder upload policy', () => {
  it('blocks Excel lock files without removing the selected batch', () => {
    const selected = [file('~$报价表.xlsx', 2), file('报价表.xlsx', 3)]
    const result = inspectInquiryUploadFiles(selected, 0)

    expect(result.temporaryFiles.map(item => item.name)).toEqual(['~$报价表.xlsx'])
    expect(result.files).toEqual(selected)
    expect(result.error).toContain('请先关闭')
  })

  it('allows normal spreadsheets and enforces the 100-file limit', () => {
    const selected = Array.from({ length: 101 }, (_, index) => file(`资料${index}.xlsx`))
    const result = inspectInquiryUploadFiles(selected, 0)

    expect(result.temporaryFiles).toEqual([])
    expect(result.error).toContain('100')
  })

  it('splits nested-folder files into bounded upload batches', () => {
    const selected = Array.from({ length: 21 }, (_, index) => file(`资料${index}.xlsx`, 2 * 1024 * 1024))
    const batches = buildInquiryUploadBatches(selected)

    expect(batches).toHaveLength(3)
    expect(batches.map(batch => batch.length)).toEqual([7, 7, 7])
    expect(batches.flat()).toEqual(selected)
  })

  it('uses browser-generated multipart boundaries and batch upload state', () => {
    expect(ordersApiSource).toContain("api.post(`/orders/${id}/files`, data)")
    expect(ordersApiSource).not.toContain("api.post(`/orders/${id}/files`, data, { headers")
    expect(orderDetailSource).toContain('buildInquiryUploadBatches')
    expect(orderDetailSource).toContain('inspectInquiryUploadFiles')
    expect(orderDetailSource).toContain('正在上传第')
  })
})

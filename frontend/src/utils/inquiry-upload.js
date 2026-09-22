export const MAX_INQUIRY_FILES = 100
export const MAX_UPLOAD_BATCH_FILES = 10
export const MAX_UPLOAD_BATCH_BYTES = 15 * 1024 * 1024

const EXCEL_SUFFIXES = new Set(['.xls', '.xlsx'])

function extensionOf(name) {
  const value = String(name || '').toLowerCase()
  const index = value.lastIndexOf('.')
  return index >= 0 ? value.slice(index) : ''
}

export function isExcelLockFile(name) {
  const value = String(name || '')
  return value.startsWith('~$') && EXCEL_SUFFIXES.has(extensionOf(value))
}

export function inspectInquiryUploadFiles(inputFiles, existingCount = 0) {
  const files = Array.from(inputFiles || [])
  const temporaryFiles = files.filter(file => isExcelLockFile(file.name))
  if (temporaryFiles.length) {
    const names = temporaryFiles.map(file => file.name).join('、')
    return {
      files,
      temporaryFiles,
      error: `检测到 Excel 临时文件：${names}，请先关闭对应工作簿后再上传`,
    }
  }
  if (existingCount + files.length > MAX_INQUIRY_FILES) {
    return {
      files,
      temporaryFiles,
      error: `每个询案最多上传${MAX_INQUIRY_FILES}个附件，当前选择后将超过限制`,
    }
  }
  if (!files.length) {
    return { files, temporaryFiles, error: '未识别到可上传的文件，请重新选择文件或文件夹' }
  }
  return { files, temporaryFiles, error: '' }
}

export function buildInquiryUploadBatches(
  files,
  maxFiles = MAX_UPLOAD_BATCH_FILES,
  maxBytes = MAX_UPLOAD_BATCH_BYTES,
) {
  const batches = []
  let batch = []
  let batchBytes = 0
  for (const file of files) {
    const size = Number(file.size) || 0
    if (batch.length && (batch.length >= maxFiles || batchBytes + size > maxBytes)) {
      batches.push(batch)
      batch = []
      batchBytes = 0
    }
    batch.push(file)
    batchBytes += size
  }
  if (batch.length) batches.push(batch)
  return batches
}

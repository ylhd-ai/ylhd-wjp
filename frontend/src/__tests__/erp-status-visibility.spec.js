import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const pageSource = fs.readFileSync(
  path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/OrderDetailPage.vue'),
  'utf8',
)

describe('ERP 状态展示范围', () => {
  it('hides the ERP status card while a manual node is current', () => {
    expect(pageSource).toContain('v-if="showErpPanel"')
    expect(pageSource).toContain('const showErpPanel = computed(() =>')
    expect(pageSource).toContain('isErpTrackingStage.value || showErpMaterialDetails.value')
  })

  it('shows a retry error when the ERP refresh endpoint reports a failure', () => {
    expect(pageSource).toContain("r.data.status === 'failed'")
    expect(pageSource).toContain("message.error(r.data.detail || 'ERP 同步失败，请稍后重试')")
  })

  it('shows ERP synchronization state without a visible polling countdown', () => {
    expect(pageSource).toContain('正在同步 ERP 数据')
    expect(pageSource).not.toContain('erpPollCountdown')
    expect(pageSource).not.toContain('下次检查')
    expect(pageSource).not.toContain('window.setInterval')
  })
})

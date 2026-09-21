import { describe, expect, it } from 'vitest'
import pageSource from '../pages/ErpConfigPage.vue?raw'
import apiSource from '../api/developer.js?raw'

describe('ERP runtime configuration', () => {
  it('renders editable runtime settings and a save action', () => {
    expect(pageSource).toContain('自动刷新')
    expect(pageSource).toContain('v-model:value="form.erp_enabled"')
    expect(pageSource).toContain('保存配置')
    expect(pageSource).toContain('status_sync_interval_minutes')
    expect(pageSource).toContain('material_sync_interval_minutes')
  })

  it('uses the developer-only update endpoint', () => {
    expect(apiSource).toContain("api.put('/developer/erp/config'")
  })
})
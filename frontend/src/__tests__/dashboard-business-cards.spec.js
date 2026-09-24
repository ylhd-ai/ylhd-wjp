import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const pagePath = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/DashboardPage.vue')
const source = fs.readFileSync(pagePath, 'utf8')
const summaryCardsSource = source.slice(source.indexOf('const summaryCards'), source.indexOf('const phaseRows'))
const text = (...codePoints) => String.fromCodePoint(...codePoints)

describe('dashboard business overview cards', () => {
  it('uses six business overview cards instead of personal or duplicate indicators', () => {
    expect(summaryCardsSource).toContain(`label: '${text(0x8ba2, 0x5355, 0x603b, 0x91cf)}'`)
    expect(summaryCardsSource).toContain(`label: '${text(0x5728, 0x5236, 0x8ba2, 0x5355)}'`)
    expect(summaryCardsSource).toContain(`label: '${text(0x672c, 0x6708, 0x65b0, 0x589e)}'`)
    expect(summaryCardsSource).toContain(`label: '${text(0x672c, 0x6708, 0x7ed3, 0x6848)}'`)
    expect(summaryCardsSource).toContain(`label: '${text(0x4ea4, 0x671f, 0x98ce, 0x9669)}'`)
    expect(summaryCardsSource).toContain(`label: '${text(0x8282, 0x70b9, 0x8d85, 0x65f6)}'`)
    expect(summaryCardsSource).not.toContain(`label: '${text(0x5f53, 0x524d, 0x5f85, 0x5904, 0x7406)}'`)
    expect(summaryCardsSource).not.toContain("label: 'ERP 鍚屾寮傚父'")
  })

  it('uses matching list filters for every drill-down card', () => {
    expect(summaryCardsSource).toContain("filterKey: ''")
    expect(summaryCardsSource).toContain("filterKey: 'month_new'")
    expect(summaryCardsSource).toContain("filterKey: 'delivery_risk'")
    expect(summaryCardsSource).toContain("filterKey: 'stage_overdue'")
    expect(source).toContain('if (!filterKey)')
  })
})

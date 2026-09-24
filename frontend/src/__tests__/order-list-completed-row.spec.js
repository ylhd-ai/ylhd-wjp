import { describe, expect, it } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const pageSource = readFileSync(resolve(process.cwd(), 'src/pages/OrderListPage.vue'), 'utf8')
const tableSource = readFileSync(resolve(process.cwd(), 'src/components/OrderTable.vue'), 'utf8')

describe('订单列表已结案行高亮', () => {
  it('仅为已结案订单提供淡绿色行样式，并透传行类', () => {
    expect(pageSource).toContain(':row-class-name="orderRowClassName"')
    expect(pageSource).toContain("row.status === 'completed' ? 'completed-order-row' : ''")
    expect(tableSource).toContain(':row-class-name="rowClassName"')
    expect(pageSource).toContain('.n-data-table-tr.completed-order-row .n-data-table-td')
    expect(pageSource).toContain('background: #effaf3')
    expect(pageSource).toContain('.n-data-table-tr.completed-order-row:hover .n-data-table-td')
    expect(pageSource).toContain('background: #e3f6ea')
  })
})

import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const testDir = path.dirname(fileURLToPath(import.meta.url))
const createSource = fs.readFileSync(path.resolve(testDir, '../pages/OrderCreatePage.vue'), 'utf8')
const listSource = fs.readFileSync(path.resolve(testDir, '../pages/OrderListPage.vue'), 'utf8')
const detailSource = fs.readFileSync(path.resolve(testDir, '../pages/OrderDetailPage.vue'), 'utf8')
const layoutSource = fs.readFileSync(path.resolve(testDir, '../components/Layout.vue'), 'utf8')
const routerSource = fs.readFileSync(path.resolve(testDir, '../router/index.js'), 'utf8')
const orderApiSource = fs.readFileSync(path.resolve(testDir, '../api/orders.js'), 'utf8')

describe('inquiry and order list updates', () => {
  it('adds optional customer level and quantity fields without input hints', () => {
    expect(createSource).toContain('customer_level')
    expect(createSource).toContain('quantity')
    expect(createSource).toContain('type="number"')
    expect(createSource).not.toContain('placeholder="请输入客户名称"')
    expect(createSource).not.toContain('placeholder="例如：XJ-202608-001"')
  })

  it('submits optional customer fields only when they have values', () => {
    expect(createSource).toContain("data.append('customer_level'")
    expect(createSource).toContain("data.append('quantity'")
  })

  it('places the inquiry number before the optional customer level', () => {
    expect(createSource.indexOf('label="询案号"')).toBeLessThan(createSource.indexOf('label="客户等级"'))
  })

  it('clears the default input hints from every inquiry field', () => {
    expect(createSource.match(/placeholder=""/g)).toHaveLength(4)
    expect(createSource).not.toContain('Please Input')
  })

  it('shows the requested order columns and removes branch progress copy', () => {
    for (const title of ['客户等级', '数量', '创建人', '创建时间']) expect(listSource).toContain(title)
    expect(listSource).not.toContain('分支进度')
    expect(listSource).not.toContain('人工节点')
    expect(listSource).not.toContain('ERP 数据待同步')
  })

  it('makes node and handler filters interactive and removes ERP filtering', () => {
    expect(listSource).toContain('stageFilter')
    expect(listSource).toContain('handlerFilter')
    expect(listSource).toContain('getOrderFilterOptions')
    expect(listSource).not.toContain('ERP 状态')
    expect(listSource).not.toContain('disabled')
  })

  it('uses two identifier lines and balanced data columns with two time fields', () => {
    expect(listSource).toContain('order-line')
    expect(listSource).toContain("title: '更新时间'")
    expect(listSource.match(/width: 120/g)).toHaveLength(8)
    expect(listSource.match(/width: 165/g)).toHaveLength(2)
  })

  it('matches the demo list layout width and scrolling rules', () => {
    expect(listSource).toContain('min-width: 1180px')
    expect(listSource).toContain('repeat(4, minmax(150px, 1fr)) minmax(230px, 1.3fr)')
    expect(listSource).toContain('min-width: 1590px')
    expect(listSource).toContain('white-space: nowrap')
    expect(listSource).not.toContain("align: 'right'")
    expect(listSource).not.toContain("fixed: 'right'")
  })

  it('shows list data and the configured handler in order detail', () => {
    for (const field of ['customer_level', 'quantity', 'current_handler_name', 'creator_name', 'updated_at']) {
      expect(detailSource).toContain(field)
    }
    expect(detailSource).toContain('当前处理人')
    expect(detailSource).not.toContain('人工节点')
  })

  it('keeps the detail action readable', () => {
    expect(listSource).toContain("type: 'primary'")
    expect(listSource).not.toContain("secondary: true")
  })

  it('removes the duplicate inquiry entry history surface', () => {
    expect(layoutSource).not.toContain('询案发起历史')
    expect(routerSource).not.toContain('EntryHistory')
    expect(orderApiSource).not.toContain('entryHistory')
  })
})

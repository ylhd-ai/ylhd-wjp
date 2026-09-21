import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const testDir = path.dirname(fileURLToPath(import.meta.url))
const indexSource = fs.readFileSync(path.resolve(testDir, '../../index.html'), 'utf8')

describe('system branding', () => {
  it('uses the requested browser title', () => {
    expect(indexSource).toContain('<title>工业智能订单协同系统</title>')
  })
})

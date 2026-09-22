import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const loginPage = fs.readFileSync(
  path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages/LoginPage.vue'),
  'utf8',
)

describe('演示登录默认值', () => {
  it('从 Vite 演示环境变量初始化账号和密码', () => {
    expect(loginPage).toContain('import.meta.env.VITE_DEMO_LOGIN_USER')
    expect(loginPage).toContain('import.meta.env.VITE_DEMO_LOGIN_PASSWORD')
    expect(loginPage).toContain('wecomUserid: demoLoginUser')
    expect(loginPage).toContain('password: demoLoginPassword')
  })
})

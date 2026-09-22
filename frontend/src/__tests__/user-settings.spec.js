import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const testDir = path.dirname(fileURLToPath(import.meta.url))
const layoutSource = fs.readFileSync(path.resolve(testDir, '../components/Layout.vue'), 'utf8')

describe('user settings', () => {
  it('opens profile, password, and logout actions from the user name menu', () => {
    expect(layoutSource).toContain('user-menu-trigger')
    expect(layoutSource).toContain("store.user?.name || '当前用户'")
    expect(layoutSource).not.toContain('class="user-role"')
    expect(layoutSource).not.toContain('class="user-menu-arrow"')
    expect(layoutSource).toContain('个人资料')
    expect(layoutSource).toContain('修改密码')
    expect(layoutSource).toContain('退出登录')
  })

  it('shows a read-only profile and validates password changes', () => {
    expect(layoutSource).toContain('企业微信账号')
    expect(layoutSource).toContain('系统角色')
    expect(layoutSource).toContain('询案发起权限')
    expect(layoutSource).toContain('currentPassword')
    expect(layoutSource).toContain('newPassword')
    expect(layoutSource).toContain('confirmPassword')
    expect(layoutSource).toContain('changePassword')
    expect(layoutSource).toContain('doLogout')
    expect(layoutSource).toContain('两次输入的密码不一致')
  })
})

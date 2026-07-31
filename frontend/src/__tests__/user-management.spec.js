import { describe, it, expect, vi, beforeEach } from 'vitest'

const { mockPut } = vi.hoisted(() => ({ mockPut: vi.fn() }))
vi.mock('axios', () => ({
  default: {
    create: () => ({
      get: vi.fn(),
      post: vi.fn(),
      put: mockPut,
      interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
    }),
  },
}))

import { resetAdminUserPassword } from '../api/config.js'
import { shouldShowPasswordResetButton } from '../pages/UserManagementPage.vue'

describe('user management API', () => {
  beforeEach(() => vi.clearAllMocks())

  it('keeps the password reset button visible before a new password is entered', () => {
    expect(shouldShowPasswordResetButton('')).toBe(true)
  })

  it('resets a user password through the dedicated admin endpoint', async () => {
    await resetAdminUserPassword(3, '123456')
    expect(mockPut).toHaveBeenCalledWith('/admin/users/3/password', { password: '123456' })
  })
})
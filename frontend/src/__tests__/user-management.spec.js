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

import { resetDeveloperUserPassword } from '../api/developer.js'

describe('developer account management API', () => {
  beforeEach(() => vi.clearAllMocks())

  it('resets a user password through the developer endpoint', async () => {
    await resetDeveloperUserPassword(3, '123456')
    expect(mockPut).toHaveBeenCalledWith('/developer/users/3/password', { password: '123456' })
  })
})
import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { buildMenuOptions } from '../components/Layout.vue'
import { canAccessRoute } from '../router/index.js'
import ApprovalFlow from '../components/ApprovalFlow.vue'
import ApprovalLevels from '../components/ApprovalLevels.vue'
import { emptyApprovalDescription } from '../pages/ApprovalPage.vue'
import { defaultTargetId, formatHistoryTitle } from '../pages/OrderDetailPage.vue'

const { mockGet } = vi.hoisted(() => ({ mockGet: vi.fn() }))
vi.mock('axios', () => ({
  default: {
    create: () => ({
      get: mockGet,
      post: vi.fn(),
      interceptors: { request: { use: vi.fn() }, response: { use: vi.fn() } },
    }),
  },
}))

describe('approval workflow frontend', () => {
  it('shows order entry only to users with the independent permission', () => {
    expect(buildMenuOptions({ role: 'viewer', canCreateOrders: true }).map(i => i.key)).toContain('/orders/create')
    expect(buildMenuOptions({ role: 'approver', canCreateOrders: false }).map(i => i.key)).not.toContain('/orders/create')
  })

  it('shows entry history to viewers and permitted entry users, but not administrators', () => {
    expect(buildMenuOptions({ role: 'viewer', canCreateOrders: false }).map(i => i.key)).toContain('/orders/entry-history')
    expect(buildMenuOptions({ role: 'approver', canCreateOrders: true }).map(i => i.key)).toContain('/orders/entry-history')
    expect(buildMenuOptions({ role: 'approver', canCreateOrders: false }).map(i => i.key)).not.toContain('/orders/entry-history')
    expect(buildMenuOptions({ role: 'admin', canCreateOrders: true }).map(i => i.key)).not.toContain('/orders/entry-history')
  })
  it('shows approval commands to approvers and viewers, but not administrators', () => {
    expect(buildMenuOptions({ role: 'approver' }).map(i => i.key)).toContain('/approval')
    expect(buildMenuOptions({ role: 'viewer' }).map(i => i.key)).toContain('/approval')
    expect(buildMenuOptions({ role: 'viewer' }).map(i => i.key)).toContain('/approval-history')
    expect(buildMenuOptions({ role: 'admin' }).map(i => i.key)).not.toContain('/approval')
  })

  it('guards the order entry route by capability', () => {
    const route = { meta: { canCreateOrders: true } }
    expect(canAccessRoute(route, { canCreateOrders: true, role: 'viewer' })).toBe(true)
    expect(canAccessRoute(route, { canCreateOrders: false, role: 'viewer' })).toBe(false)
  })

  it('renders six workflow nodes with status classes and arrows', () => {
    const nodes = Array.from({ length: 6 }, (_, index) => ({
      node_id: index + 1,
      name: `Node ${index + 1}`,
      status: index === 0 ? 'current' : 'pending',
      levels: [],
    }))
    const wrapper = mount(ApprovalFlow, { props: { nodes } })
    expect(wrapper.findAll('.flow-node')).toHaveLength(6)
    expect(wrapper.findAll('.flow-arrow')).toHaveLength(5)
    expect(wrapper.find('.flow-node.current').exists()).toBe(true)
  })

  it('defaults the approval route to the first configured target', () => {
    expect(defaultTargetId([3, 5])).toBe(3)
    expect(defaultTargetId([])).toBe(null)
  })

  it('renders skipped workflow nodes and explains skip history', () => {
    const wrapper = mount(ApprovalFlow, {
      props: {
        nodes: [{ node_id: 2, name: 'Node 2', status: 'skipped', levels: [] }],
      },
    })
    expect(wrapper.find('.flow-node.skipped').exists()).toBe(true)
    expect(wrapper.text()).toContain('已跳过')
    expect(formatHistoryTitle({
      action: 'skip',
      from_node: 2,
      to_node: 4,
      operator_name: 'Approver',
    })).toContain('已跳过')
  })

  it('explains that only current-level assignments appear in an empty approval queue', () => {
    expect(emptyApprovalDescription).toContain('当前级别')
  })

  it('keeps multi-level details collapsed until requested', async () => {
    const wrapper = mount(ApprovalLevels, {
      props: {
        levels: [{ id: 1, level_order: 1, name: '订单初审', approval_mode: 'sequential', required_count: 1, approved_count: 0, status: 'in_progress', approvers: [], records: [] }],
      },
    })
    expect(wrapper.find('.level-list').exists()).toBe(false)
    await wrapper.get('button').trigger('click')
    expect(wrapper.find('.level-list').exists()).toBe(true)
    expect(wrapper.text()).toContain('订单初审')
  })
})

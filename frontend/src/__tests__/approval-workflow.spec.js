import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { buildMenuOptions } from '../components/Layout.vue'
import { canAccessRoute } from '../router/index.js'
import ApprovalFlow from '../components/ApprovalFlow.vue'
import ApprovalLevels from '../components/ApprovalLevels.vue'
import { emptyApprovalDescription } from '../pages/ApprovalPage.vue'
import { buildCompactHistoryTimeline, buildHistoryTimeline, defaultApprovalDetailNode, defaultTargetId, formatHistoryTitle } from '../pages/OrderDetailPage.vue'
import approvalHistorySource from '../pages/ApprovalHistoryPage.vue?raw'
import transitionHistorySource from '../pages/TransitionHistoryPage.vue?raw'
import orderDetailSource from '../pages/OrderDetailPage.vue?raw'
import layoutSource from '../components/Layout.vue?raw'
import routerSource from '../router/index.js?raw'
import { nodeLabels } from '../utils/constants.js'
import { buildContinuousStages } from '../components/ContinuousFlow.vue'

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
  it('numbers finance reference price as stage three before customer price confirmation', () => {
    const stages = buildContinuousStages('finance_reference_price')

    expect(stages[2]).toMatchObject({
      code: 'finance_reference_price',
      label: '财务已给出参考价',
      status: 'current',
    })
    expect(stages[3]).toMatchObject({
      code: 'final_price_confirm',
      label: '客户已确认价格',
      status: 'pending',
    })
  })
  it('uses the current six business node labels', () => {
    expect(nodeLabels).toEqual({
      1: '客户下单',
      2: '下ERP订单',
      3: '订单评审',
      4: '采购订单申请',
      5: '出货申请',
      6: '出货财务复核',
    })
  })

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
      can_view_detail: index === 0,
    }))
    const wrapper = mount(ApprovalFlow, { props: { nodes, selectedNodeId: 1 } })
    expect(wrapper.findAll('.flow-node')).toHaveLength(6)
    expect(wrapper.findAll('.flow-arrow')).toHaveLength(5)
    expect(wrapper.find('.flow-node.current').exists()).toBe(true)
    expect(wrapper.find('.flow-node.selected').exists()).toBe(true)
  })

  it('only emits node selection for nodes the user may view', async () => {
    const wrapper = mount(ApprovalFlow, {
      props: {
        nodes: [
          { node_id: 1, name: 'Allowed', status: 'current', can_view_detail: true },
          { node_id: 2, name: 'Denied', status: 'pending', can_view_detail: false },
        ],
      },
    })
    await wrapper.get('[data-node-id="1"]').trigger('click')
    expect(wrapper.emitted('node-select')).toEqual([[expect.objectContaining({ node_id: 1 })]])
    const denied = wrapper.get('[data-node-id="2"]')
    expect(denied.attributes('disabled')).toBeDefined()
    expect(denied.attributes('title')).toBe('无权查看该节点审批明细')
  })

  it('defaults observers to the current node and approvers to an allowed node', () => {
    const nodes = [
      { node_id: 1, status: 'completed', can_view_detail: true },
      { node_id: 2, status: 'current', can_view_detail: false },
      { node_id: 3, status: 'pending', can_view_detail: true },
    ]
    expect(defaultApprovalDetailNode(nodes, 'viewer')).toBe(2)
    expect(defaultApprovalDetailNode(nodes, 'approver')).toBe(1)
    expect(defaultApprovalDetailNode(nodes.map(node => ({ ...node, can_view_detail: false })), 'approver')).toBe(null)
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

  it('groups approval records by round and collapses history by default', async () => {
    const levels = [{ id: 1, level_order: 1, name: '客户下单', approval_mode: 'sequential', required_count: 1, approved_count: 1, status: 'completed', approvers: [], records: [{ id: 1, user_name: '审批人1', action: 'approve', comment: '第一轮', created_at: '2026-08-04T08:00:00' }] }]
    const wrapper = mount(ApprovalLevels, {
      props: {
        nodeName: '客户下单',
        rounds: [
          { round_number: 1, started_at: '2026-08-04T08:00:00', levels },
          { round_number: 2, started_at: '2026-08-04T09:00:00', levels: [{ ...levels[0], records: [{ id: 2, user_name: '审批人1', action: 'approve', comment: '第二轮', created_at: '2026-08-04T09:05:00' }] }] },
        ],
      },
    })
    expect(wrapper.text()).toContain('第 1 轮审批')
    expect(wrapper.text()).toContain('第 2 轮审批')
    expect(wrapper.text()).not.toContain('第一轮')
    expect(wrapper.text()).toContain('第二轮')
    await wrapper.get('[data-round="1"]').trigger('click')
    expect(wrapper.text()).toContain('第一轮')
  })

  it('groups same-node approvals into the next transition and keeps every raw record', () => {
    const history = [
      { id: 1, action: 'submit', from_node: 0, to_node: 1, operator_name: '录入人' },
      { id: 2, action: 'approve', from_node: 1, to_node: 1, operator_name: '审批人1' },
      { id: 3, action: 'approve', from_node: 1, to_node: 3, operator_name: '审批人2' },
      { id: 4, action: 'reject', from_node: 3, to_node: 1, operator_name: '审批人1' },
    ]

    const timeline = buildHistoryTimeline(history)

    expect(timeline).toHaveLength(3)
    expect(timeline[1].details.map(item => item.id)).toEqual([2, 3])
    expect(timeline.flatMap(item => item.details).map(item => item.id).sort()).toEqual([1, 2, 3, 4])
  })

  it('creates an ungrouped terminal entry for same-node approvals', () => {
    const timeline = buildHistoryTimeline([
      { id: 10, action: 'approve', from_node: 6, to_node: 6, operator_name: '审批人2' },
    ])

    expect(timeline).toEqual([
      expect.objectContaining({ id: 'pending-6', details: [expect.objectContaining({ id: 10 })] }),
    ])
  })

  it('keeps approval records under the major node after entry material is grouped', () => {
    const timeline = buildCompactHistoryTimeline([
      { id: 1, action: 'submit', from_node: 0, to_node: 1 },
      { id: 2, action: 'stage_complete', from_node: 1, to_node: 1, from_stage_code: 'bom_supplement', to_stage_code: 'final_price_confirm' },
      { id: 3, action: 'stage_reject', from_node: 1, to_node: 1, from_stage_code: 'final_price_confirm', to_stage_code: 'bom_supplement' },
      { id: 4, action: 'approve', from_node: 1, to_node: 2 },
    ], 2)

    expect(timeline).toHaveLength(3)
    expect(timeline[0].materialRecords.map(item => item.id)).toEqual([2, 3])
    expect(timeline[1]).toMatchObject({ nodeId: 1, materialRecords: [], approvalRecords: [expect.objectContaining({ id: 4 })] })
  })

  it('groups material steps before customer order under inquiry entry', () => {
    const timeline = buildCompactHistoryTimeline([
      { id: 1, action: 'submit', from_node: 0, to_node: 1 },
      { id: 2, action: 'stage_complete', from_node: 1, to_node: 1, from_stage_code: 'bom_supplement', to_stage_code: 'final_price_confirm' },
      { id: 3, action: 'stage_complete', from_node: 1, to_node: 1, from_stage_code: 'drawing_email_upload', to_stage_code: 'drawing_confirm' },
    ], 1)

    expect(timeline[0].materialRecords.map(item => item.id)).toEqual([2, 3])
    expect(timeline[1].materialRecords).toEqual([])
  })

  it('groups every inter-node material step under the preceding major node', () => {
    const timeline = buildCompactHistoryTimeline([
      { id: 1, action: 'submit', from_node: 0, to_node: 1 },
      { id: 2, action: 'approve', from_node: 1, to_node: 2 },
      { id: 3, action: 'stage_complete', from_node: 2, to_node: 2, from_stage_code: 'project_form_submit', to_stage_code: 'project_form_supplement' },
      { id: 4, action: 'project_update', from_node: 2, to_node: 2, from_stage_code: 'project_form_supplement', to_stage_code: 'project_form_supplement' },
      { id: 5, action: 'stage_complete', from_node: 2, to_node: 2, from_stage_code: 'rd_material_confirm', to_stage_code: 'erp_order' },
      { id: 6, action: 'approve', from_node: 2, to_node: 3 },
      { id: 7, action: 'stage_complete', from_node: 3, to_node: 3, from_stage_code: 'future_material', to_stage_code: 'order_review' },
    ], 4)

    expect(timeline.find(item => item.nodeId === 1)?.materialRecords.map(item => item.id)).toEqual([3, 4, 5])
    expect(timeline.find(item => item.nodeId === 2)?.materialRecords.map(item => item.id)).toEqual([7])
    expect(timeline.some(item => item.nodeId === 3)).toBe(false)
  })

  it('does not treat inquiry submission as an approval record', () => {
    const timeline = buildCompactHistoryTimeline([
      { id: 1, action: 'submit', from_node: 0, to_node: 1, created_at: '2026-08-13T09:00:00' },
    ], 1)

    expect(timeline[0]).toMatchObject({
      title: '询案录入',
      details: [],
      materialRecords: [],
      approvalRecords: [],
      created_at: '2026-08-13T09:00:00',
    })
  })

  it('shows project number first in approval history without exposing order number', () => {
    expect(approvalHistorySource).toContain("title: '立项号'")
    expect(approvalHistorySource).toContain("key: 'project_no'")
    expect(approvalHistorySource).toContain("row.project_no || '暂无立项号'")
    expect(approvalHistorySource).not.toContain("key: 'order_no'")
  })

  it('adds inquiry number after project number in approval history', () => {
    expect(approvalHistorySource).toContain("title: '询案号'")
    expect(approvalHistorySource.indexOf("key: 'project_no'")).toBeLessThan(approvalHistorySource.indexOf("key: 'inquiry_no'"))
  })

  it('adds a transition history page alongside approval history', () => {
    expect(layoutSource).toContain("key: '/transition-history'")
    expect(routerSource).toContain("path: 'transition-history'")
  })

  it('uses the approved fields and material-only results in transition history', () => {
    for (const field of ['立项号', '询案号', '客户名称', '流转节点', '操作人', '结果', '操作意见', '操作时间']) {
      expect(transitionHistorySource).toContain(`title: '${field}'`)
    }
    expect(transitionHistorySource).toContain("row.action === 'stage_complete' ? '资料完成' : '资料驳回'")
    expect(transitionHistorySource).toContain('myTransitionHistory')
  })

  it('shows opinions only for rejected transitions and aligns both history tables', () => {
    expect(transitionHistorySource).toContain("row.action === 'stage_reject' ? (row.comment || '-') : '-'")
    expect(transitionHistorySource).toContain("key: 'comment', width: 220, align: 'center'")
    expect(approvalHistorySource).toContain("key: 'comment', width: 220, align: 'center'")
  })

  it('returns to transition history with a business message when detail access is lost', () => {
    expect(orderDetailSource).toContain("resolveOrderDetailReturnTo(route.query.return_to).startsWith('/transition-history')")
    expect(orderDetailSource).toContain('您暂无后续详情查看权限，可在流转历史查看本人操作记录')
  })
})

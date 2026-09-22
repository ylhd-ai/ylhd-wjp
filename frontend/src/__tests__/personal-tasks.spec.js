import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const here = path.dirname(fileURLToPath(import.meta.url))
const frontendRoot = path.resolve(here, '..')
const read = (relativePath) => fs.readFileSync(path.join(frontendRoot, relativePath), 'utf8')

describe('personal tasks frontend contract', () => {
  it('provides the personal task API operations', () => {
    const source = read('api/tasks.js')

    expect(source).toContain("api.get('/tasks', { params })")
    expect(source).toContain("api.post('/tasks/manual'")
    expect(source).toContain("api.patch(`/tasks/manual/${id}`")
    expect(source).toContain("api.post(`/tasks/manual/${id}/complete`")
    expect(source).toContain("api.delete(`/tasks/manual/${id}`)")
    expect(source).toContain('export function getPersonalTasks')
    expect(source).toContain('export function createManualTask')
    expect(source).toContain('export function updateManualTask')
    expect(source).toContain('export function completeManualTask')
    expect(source).toContain('export function deleteManualTask')
  })

  it('registers the standalone route and navigation entry', () => {
    const router = read('router/index.js')
    const layout = read('components/Layout.vue')

    expect(router).toContain("path: 'my-tasks'")
    expect(router).toContain("name: 'PersonalTasks'")
    expect(router).toContain("PersonalTasksPage.vue")
    expect(layout).toContain("key: '/my-tasks'")
  })

  it('renders summary states and separates system and manual task actions', () => {
    const source = read('pages/PersonalTasksPage.vue')

    expect(source).toContain('全部')
    expect(source).toContain('待处理')
    expect(source).toContain('今日到期')
    expect(source).toContain('已完成')
    expect(source).toContain('系统任务')
    expect(source).toContain('个人事项')
    expect(source).toContain('进入订单')
    expect(source).toContain('新建个人事项')
    expect(source).toContain('编辑')
    expect(source).toContain('完成')
    expect(source).toContain('删除')
    expect(source).toContain('loading')
    expect(source).toContain('errorMessage')
    expect(source).toContain('empty')
    expect(source).toContain("task.task_type === 'system'")
    expect(source).toContain('completeManualTask')
    expect(source).toContain('deleteManualTask')
  })

  it('matches the confirmed workbench layout with search, filters, tabs, and task cards', () => {
    const source = read('pages/PersonalTasksPage.vue')

    for (const token of [
      'task-toolbar',
      'task-tabs',
      'task-card',
      'searchQuery',
      'priorityFilter',
      'statusFilter',
      '已逾期',
      '本周已完成',
      '按截止时间排序',
    ]) {
      expect(source).toContain(token)
    }
    expect(source).not.toContain('task-check')
    expect(source).toContain('project_no')
    expect(source).toContain('inquiry_no')
    expect(source).toContain('customer_name')
    expect(source).toContain('task-status')
    expect(source).toContain('formatDueStatus')
    expect(source).toContain('parseDateTime')
    expect(source).toContain('距离逾期还有')
    expect(source).toContain('应完成时间')
    expect(source).toContain('orderDetailLocation')
    expect(source).toContain("'/my-tasks'")
    expect(source).not.toContain('当前节点：{{ task.stage_name')
  })

  it('keeps system-task navigation separate from manual-task mutations', () => {
    const source = read('pages/PersonalTasksPage.vue')

    expect(source).toContain('v-if="task.task_type === \'system\'"')
    expect(source).toContain('@click="openOrder(task.order_id)"')
    expect(source).toContain('task.status !== \'completed\'')
    expect(source).not.toContain('completeManualTask(task.order_id)')
    expect(source).not.toContain('deleteManualTask(task.order_id)')
  })
})

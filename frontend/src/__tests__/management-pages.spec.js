import { describe, expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const pagesDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../pages')

function readPage(name) {
  return fs.readFileSync(path.join(pagesDir, name), 'utf8')
}

describe('订单管理与流程配置页面结构', () => {
  it('订单管理页包含截图式筛选、订单卡片和可导航标识', () => {
    const source = readPage('OrderListPage.vue')

    expect(source).toContain('filter-bar')
    expect(source).toContain('order-list-card')
    expect(source).toContain('询案号')
    expect(source).toContain('立项号')
    expect(source).toContain('lifecycle')
    expect(source).toContain('router.push')
  })

  it('流程配置页按全局版本编辑节点规则，不再包含旧版审批/PMC 专用配置', () => {
    const source = readPage('WorkflowConfigPage.vue')

    expect(source).toContain('workflow-config-page')
    expect(source).toContain('getStageConfigs')
    expect(source).toContain('updateStageConfig')
    expect(source).toContain('n-collapse')
    expect(source).toContain('const expandedPhases = ref([])')
    expect(source).toContain('selectedStageCode.value = null')
    expect(source).toContain('保存当前节点')
    expect(source).toContain('rule-header-actions')
    expect(source).toContain('updated_by_name')
    expect(source).toContain('updated_at')
    expect(source).not.toContain('提醒对象')
    expect(source).not.toContain('reminder_recipients')
    expect(source).toContain('reject_target_stage_codes')
    expect(source).toContain('special_target_stage_codes')
    expect(source).toContain('完成方式')
    expect(source).not.toContain('pmc-config-card')
    expect(source).not.toContain('erp-sync-card')
    expect(source).not.toContain('sync-results-card')
    expect(source).not.toContain('NodeTransitionsEditor')
    expect(source).not.toContain('doRevertNode')
    expect(source).not.toContain('confirmEditNode')
  })

  it('按阶段折叠展示时限配置并按业务顺序展示异常提醒日志', () => {
    const source = readPage('ReminderConfigPage.vue')

    expect(source).toContain('sla-phases')
    expect(source).toContain('n-collapse')
    expect(source).toContain('const expandedPhases = ref([])')
    expect(source).toContain('phase.rules')
    for (const title of ['询案号', '立项号', '阶段', '节点', '处理人', '触发类型', '提醒触发时间', '原提醒时间', '提醒状态']) {
      expect(source).toContain(`title: '${title}'`)
    }
    expect(source).not.toContain('创建时间')
    expect(source).not.toContain('Outbox 状态')
  })

  it('用户管理页将负责节点编码显示为中文名称', () => {
    const source = readPage('UserManagementPage.vue')

    expect(source).toContain("import { stageLabels } from '../utils/constants'")
    expect(source).toContain('map(code => stageLabels[code] || code)')
  })
})

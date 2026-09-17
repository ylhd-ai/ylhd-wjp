# 全屏页面与流程配置重构 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 统一全宽卡片页面，并提供可保存的连续节点规则和 ERP 定时同步设置。

**Architecture:** `Layout.vue` 负责唯一的全局布局；页面只负责内容卡片。后台在 `OrderStageConfig` 上提供连续节点规则接口，并新增单行 ERP 调度设置；流程配置页不再使用旧六节点跳转接口。

**Tech Stack:** Vue 3、Naive UI、Vitest、FastAPI、SQLAlchemy Async、Alembic、unittest。

## Global Constraints

- 只有询案发起表单居中限宽，其他页面使用侧栏右侧的全部可用宽度。
- 不新增任何审批界面、审批文案或审批配置。
- ERP 未接入时只保存调度参数，不展示伪同步成功、伪日志，也不改变订单数据。
- 仅管理员可修改流程规则、节点处理人和 ERP 调度设置。

---

### Task 1: 全局版面与入口

**Files:**
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`
- Modify: `frontend/src/__tests__/continuous-flow.spec.js`
- Modify: `frontend/src/components/Layout.vue`
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/src/pages/OrderListPage.vue`
- Modify: `frontend/src/pages/OrderCreatePage.vue`
- Modify: `frontend/src/pages/OrderDetailPage.vue`

**Interfaces:** Consumes `buildMenuOptions(store)`; produces全宽内容壳和唯一保留菜单创建入口。

- [ ] **Step 1: 写失败测试**

```js
it('removes narrow page containers and duplicated entry points', () => {
  expect(read('../components/Layout.vue')).not.toContain('header-title')
  expect(read('../pages/DashboardPage.vue')).not.toContain('prototype-notice')
  expect(read('../pages/DashboardPage.vue')).not.toContain('max-width: 1200px')
  expect(read('../pages/OrderListPage.vue')).not.toContain('新建询案')
  expect(read('../pages/OrderListPage.vue')).not.toContain('max-width: 1180px')
})
```

- [ ] **Step 2: 确认失败** — Run `npm test -- --run frontend/src/__tests__/frontend-fixes.spec.js`; expected FAIL because the old markup exists.

- [ ] **Step 3: 最小实现** — 删除顶栏左侧标题、看板原型提示和订单列表创建按钮；将看板、列表、详情改为 `width:100%; max-width:none; margin:0`；将 `OrderCreatePage.vue` 改为 `width:min(100%,760px); margin:0 auto`。

- [ ] **Step 4: 确认通过** — Run `npm test -- --run frontend/src/__tests__/frontend-fixes.spec.js frontend/src/__tests__/continuous-flow.spec.js`; expected PASS.

- [ ] **Step 5: 提交** — `git add frontend/src/components/Layout.vue frontend/src/pages/DashboardPage.vue frontend/src/pages/OrderListPage.vue frontend/src/pages/OrderCreatePage.vue frontend/src/pages/OrderDetailPage.vue frontend/src/__tests__/frontend-fixes.spec.js frontend/src/__tests__/continuous-flow.spec.js && git commit -m "功能：统一全宽页面与询案入口"`。

### Task 2: 询案历史状态文案

**Files:**
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`
- Modify: `frontend/src/pages/EntryHistoryPage.vue`

**Interfaces:** Produces `normalizeLifecycleStatus(value)` and `entryStatusLabel(value)` for API status strings.

- [ ] **Step 1: 写失败测试**

```js
it('maps entry-history lifecycle values to Chinese labels', async () => {
  const page = await import('../pages/EntryHistoryPage.vue')
  expect(page.entryStatusLabel(page.normalizeLifecycleStatus('IN-PROGRESS'))).toBe('进行中')
  expect(page.entryStatusLabel(page.normalizeLifecycleStatus('pending'))).toBe('待处理')
})
```

- [ ] **Step 2: 确认失败** — Run `npm test -- --run frontend/src/__tests__/frontend-fixes.spec.js`; expected FAIL because helper exports do not exist.

- [ ] **Step 3: 最小实现**

```js
export const normalizeLifecycleStatus = value => String(value || '').trim().toLowerCase().replace(/[\s-]+/g, '_')
export const entryStatusLabel = value => ({ in_progress:'进行中', pending:'待处理', paused:'已暂停', terminated:'已终止', rejected:'已驳回', completed:'已完成' })[value] || '待处理'
```

在表格标签渲染前调用这两个函数，保留接口筛选枚举。

- [ ] **Step 4: 确认通过** — Run `npm test -- --run frontend/src/__tests__/frontend-fixes.spec.js`; expected PASS.

- [ ] **Step 5: 提交** — `git add frontend/src/pages/EntryHistoryPage.vue frontend/src/__tests__/frontend-fixes.spec.js && git commit -m "修复：统一询案历史状态文案"`。

### Task 3: 连续节点与 ERP 调度后台 API

**Files:**
- Create: `backend/app/db/migrations/versions/014_add_erp_sync_settings.py`
- Modify: `backend/app/workflow/level_models.py`
- Modify: `backend/app/admin/schemas.py`
- Modify: `backend/app/admin/routes.py`
- Modify: `backend/tests/test_order_flow_configuration.py`

**Interfaces:** Produces `GET/PUT /api/admin/config/stage-rules/{stage_code}` and `GET/PUT /api/admin/config/erp-sync-settings` under `require_admin`.

- [ ] **Step 1: 写失败测试**

```python
def test_rejects_a_skip_target_before_its_source_stage(self):
    with self.assertRaises(ValueError):
        validate_stage_rule('pmc_calculation_complete', [], ['erp_order_reviewed'])

def test_rejects_unsupported_erp_sync_interval(self):
    with self.assertRaises(ValueError):
        validate_erp_sync_settings(7, '08:00-20:00')
```

- [ ] **Step 2: 确认失败** — Run `python -m unittest backend.tests.test_order_flow_configuration -v`; expected FAIL because validation is absent.

- [ ] **Step 3: 最小实现** — 创建仅含 `interval_minutes`、`execution_window`、`updated_at` 的 `ErpSyncSettings` 表和模型；用 `get_stage()` 校验规则目标：驳回目标必须位于来源之前，跳过目标必须位于来源之后。间隔只接受 5、15、30、60，时间段符合 `HH:MM-HH:MM`。保存规则时将节点编码逗号序列化到现有 `OrderStageConfig` 字段；首次读取调度设置返回默认单行配置。

- [ ] **Step 4: 确认通过** — Run `python -m unittest backend.tests.test_order_flow_configuration -v`; expected PASS.

- [ ] **Step 5: 提交** — `git add backend/app/db/migrations/versions/014_add_erp_sync_settings.py backend/app/workflow/level_models.py backend/app/admin/schemas.py backend/app/admin/routes.py backend/tests/test_order_flow_configuration.py && git commit -m "功能：增加连续节点与ERP调度配置"`。

### Task 4: 重建流程配置页面

**Files:**
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`
- Modify: `frontend/src/api/config.js`
- Modify: `frontend/src/pages/WorkflowConfigPage.vue`
- Delete: `frontend/src/components/NodeTransitionsEditor.vue`

**Interfaces:** Consumes Task 3 APIs and existing stage-assignee APIs; produces一个节点处理人列表、PMC 特殊流转规则卡、ERP 调度卡。

- [ ] **Step 1: 写失败测试**

```js
it('uses one assignee editor and avoids fake ERP controls', () => {
  const source = read('../pages/WorkflowConfigPage.vue')
  expect(source).not.toContain('NodeTransitionsEditor')
  expect(source).not.toContain('showSaveGuidance')
  expect(source).not.toContain('立即同步')
  expect(source).not.toContain('最近同步结果')
  expect(source).toContain('saveStageRule')
  expect(source).toContain('saveErpSyncSettings')
})
```

- [ ] **Step 2: 确认失败** — Run `npm test -- --run frontend/src/__tests__/frontend-fixes.spec.js`; expected FAIL due to old duplicate and placeholder controls.

- [ ] **Step 3: 最小实现** — `config.js` 增加 `getStageRules`、`updateStageRule`、`getErpSyncSettings`、`updateErpSyncSettings`。配置页将处理人按六阶段分组，PMC 只作视觉强调；删除第二套 PMC 保存行、全局伪保存、旧节点跳转编辑器和伪同步结果。仅 PMC 运算完成节点显示可跳过目标选择和保存。ERP 卡显示参数、保存时间和“等待 ERP 接口接入”。

- [ ] **Step 4: 确认通过** — Run `npm test -- --run frontend/src/__tests__/frontend-fixes.spec.js`; expected PASS.

- [ ] **Step 5: 提交** — `git add frontend/src/api/config.js frontend/src/pages/WorkflowConfigPage.vue frontend/src/components/NodeTransitionsEditor.vue frontend/src/__tests__/frontend-fixes.spec.js && git commit -m "功能：重构连续流转配置页面"`。

### Task 5: 受控的无需运算流转

**Files:**
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/tests/test_order_flow_lifecycle.py`
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/__tests__/continuous-flow.spec.js`

**Interfaces:** Produces `POST /api/orders/{order_id}/skip-stage` with `{target_stage_code,reason}`; order details include configured `allowed_skip_targets` and `allowed_return_targets`.

- [ ] **Step 1: 写失败测试**

```python
async def test_skip_requires_configured_target_and_reason(self):
    with self.assertRaisesRegex(ValueError, '原因'):
        await service.skip_stage(db, order, user, 'plan_order_approved', '')
    updated = await service.skip_stage(db, order, user, 'plan_order_approved', '无需运算')
    self.assertEqual('plan_order_approved', updated.current_stage_code)
```

- [ ] **Step 2: 确认失败** — Run `python -m unittest backend.tests.test_order_flow_lifecycle -v`; expected FAIL because `skip_stage` does not exist.

- [ ] **Step 3: 最小实现** — 仅在当前阶段为 `pmc_calculation_complete`、当前处理人有权限、目标位于保存的 `allowed_skip_stage_codes` 且理由非空时跳转；写入历史。详情页仅在接口返回允许目标时显示“此订单无需运算”，弹窗必须选择目标并填写原因。驳回按钮只展示后台返回的允许范围。

- [ ] **Step 4: 确认通过** — Run `python -m unittest backend.tests.test_order_flow_lifecycle -v; npm test -- --run frontend/src/__tests__/continuous-flow.spec.js`; expected PASS.

- [ ] **Step 5: 提交** — `git add backend/app/orders/service.py backend/app/orders/routes.py backend/app/orders/schemas.py backend/tests/test_order_flow_lifecycle.py frontend/src/api/orders.js frontend/src/pages/OrderDetailPage.vue frontend/src/__tests__/continuous-flow.spec.js && git commit -m "功能：支持配置化无需运算跳转"`。

### Task 6: 完整验证与部署

**Files:**
- Modify: `docs/superpowers/plans/2026-09-17-fullscreen-layout-and-flow-config.md`

**Interfaces:** Consumes Tasks 1–5; produces经过完整测试、构建、部署和浏览器视觉验收的服务。

- [ ] **Step 1: 全量验证** — Run `npm test; npm run build; python -m unittest discover -s backend/tests -v`; expected all PASS.
- [ ] **Step 2: 部署** — Run `docker compose -f docker-compose.yml up -d --build backend frontend`; expected both services running and `http://127.0.0.1/` returns HTTP 200.
- [ ] **Step 3: 浏览器验收** — 检查看板、订单列表、询案发起、询案历史、订单详情、流程配置：顶栏仅用户与退出；宽屏不受 1200px 限制；列表无创建按钮；询案表单居中；历史状态为中文；配置页无审批、伪同步或旧跳转编辑器。
- [ ] **Step 4: 提交验收记录** — `git add docs/superpowers/plans/2026-09-17-fullscreen-layout-and-flow-config.md && git commit -m "测试：核对全屏布局与流程配置"`。

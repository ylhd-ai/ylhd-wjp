# 节点级流程配置与流转修正实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task with review checkpoints.

**Goal:** 取消流程版本管理，将流程规则改为节点级即时生效配置，并修正驳回默认目标、文件权限、ERP 状态和流程配置前端界面。

**Architecture:** 用一张以 `stage_code` 唯一的节点配置表及其处理人关联表替代版本规则运行时读取；订单只保留当前节点，所有未完成节点运行时读取最新配置。管理端提供节点列表读取和单节点更新接口，前端按阶段折叠节点并单独保存。

**Tech Stack:** FastAPI、异步 SQLAlchemy、Alembic、Pydantic v2、Vue 3 Composition API、Naive UI、Vitest、unittest、Docker Compose。

## Global Constraints

- 不恢复或新增流程版本、草稿、发布业务流程。
- 未配置驳回目标时只补当前流程顺序的前一个节点；已有非空配置必须保留。
- `edit_existing` 只允许编辑已有文件，不允许通过上传接口创建新文件。
- `auto` 仅保留结案节点内部闭环，不能从前端配置普通节点。
- 只修改本任务文件；保留工作区已有 `backend/app/erp/` 和 ERP 测试改动。
- 完成前运行后端相关测试、前端 Vitest、前端构建、Docker 前后端重建和 `git diff --check`。

---

### Task 1: 建立节点级配置数据模型和迁移

**Files:**
- Create: `backend/app/db/migrations/versions/022_replace_workflow_versions_with_stage_configs.py`
- Modify: `backend/app/workflow/config_models.py`
- Modify: `backend/app/db/migrations/env.py`
- Modify: `backend/app/orders/models.py`
- Modify: `backend/app/orders/schemas.py`
- Test: `backend/tests/test_node_level_workflow_config.py`

**Interfaces:**
- Produces `WorkflowStageConfig` keyed by `stage_code`, `WorkflowStageConfigAssignee`, and order runtime records without a workflow-version dependency.
- The migration copies the latest draft configuration when present, otherwise the latest published configuration, otherwise fixed defaults; it fills empty reject targets from the immediate predecessor and preserves non-empty targets.

- [ ] **Step 1: Write failing persistence and migration tests.**

  Add tests proving every fixed stage has one node-level config, the migrated config selects draft-before-published, empty reject targets use the previous stage, non-empty reject targets remain unchanged, and order/history model access no longer requires `workflow_version_id`.

- [ ] **Step 2: Run the focused backend test and verify the expected failure.**

  Run `python -m pytest backend/tests/test_node_level_workflow_config.py -q` from `E:\damo`.

  Expected: FAIL because the node-level model and migration are not implemented.

- [ ] **Step 3: Implement the node-level tables and model mapping.**

  Define a unique `stage_code` rule table with the existing enabled, completion, file, target, reminder and JSON fields, plus an assignee join table. Remove version foreign keys from the active `Order` and `OrderHistory` mappings while retaining node and stage history fields.

- [ ] **Step 4: Implement the Alembic migration.**

  Create the new tables, copy rules and active assignees from the selected source version, synthesize defaults for missing nodes, add missing predecessor reject targets only for empty arrays, update orders without changing their current stage, then remove old version foreign keys, version columns, rule tables and version tables. Make downgrade recreate the legacy tables from the node-level snapshot so the migration is reversible in development.

- [ ] **Step 5: Run the focused backend tests and migration checks.**

  Run `python -m pytest backend/tests/test_node_level_workflow_config.py -q` and `python -m alembic upgrade head` in the backend environment.

  Expected: PASS and the database reaches revision `023`.

### Task 2: Refactor workflow service and admin API to node-level immediate saves

**Files:**
- Modify: `backend/app/workflow/config_service.py`
- Modify: `backend/app/workflow/config_models.py`
- Modify: `backend/app/admin/routes.py`
- Modify: `backend/app/admin/schemas.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/workflow/reminder_service.py`
- Modify: `backend/app/dashboard/queries.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/workflow/inquiry_stages.py`
- Test: `backend/tests/test_workflow_admin_api.py`
- Test: `backend/tests/test_inquiry_workflow.py`
- Test: `backend/tests/test_order_search.py`
- Test: `backend/tests/test_reminder_service.py`
- Test: `backend/tests/test_dashboard_scope.py`

**Interfaces:**
- `GET /api/admin/config/stages` returns all current node configs grouped by the fixed catalogue.
- `PUT /api/admin/config/stages/{stage_code}` validates and saves one node config immediately.
- `get_order_stage_rule(db, order)` resolves only by `order.current_stage_code`; it returns current assignees and current targets.

- [ ] **Step 1: Add failing service/API tests.**

  Add tests for single-node save persistence, immediate runtime visibility on an existing order, no version endpoints, default predecessor reject targets, retention of configured reject targets, and rejection of `auto` for non-terminal nodes.

- [ ] **Step 2: Run the focused tests and verify failure.**

  Run `python -m pytest backend/tests/test_workflow_admin_api.py backend/tests/test_inquiry_workflow.py backend/tests/test_order_search.py -q`.

  Expected: FAIL on node-level endpoints and version-independent runtime behavior.

- [ ] **Step 3: Replace version service functions with node-level functions.**

  Implement list/get/update helpers keyed by `stage_code`, validate the full fixed catalogue without requiring a full payload, preserve non-empty reject targets, and assign active users through the node-level join table. Keep `auto` as an internal runtime value only for `case_closed`; exposed completion options are `manual` and `erp`.

- [ ] **Step 4: Replace admin routes and remove version route handlers.**

  Add the list and single-node PUT routes, remove `/workflow/versions`, `/workflow/draft` and `/workflow/draft/publish`, remove version response fields and ERP pending warnings, and keep audit logging at node-save granularity.

- [ ] **Step 5: Switch order runtime and response construction.**

  Update completion, rejection, handler lookup, filter options, permissions and order detail response to read the node-level rule. Remove workflow version number response data. Default reject options come from the saved node rule, with the predecessor already present when configuration was empty.

- [ ] **Step 6: Run focused backend tests and API schema checks.**

  Run `python -m pytest backend/tests/test_workflow_admin_api.py backend/tests/test_inquiry_workflow.py backend/tests/test_order_search.py -q`.

  Expected: PASS with no references to version-specific runtime lookup.

### Task 3: Implement the four file permission modes

**Files:**
- Modify: `backend/app/workflow/config_service.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/files.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/admin/schemas.py`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/pages/WorkflowConfigPage.vue`
- Test: `backend/tests/test_inquiry_files.py`
- Test: `backend/tests/test_inquiry_workflow.py`
- Test: `frontend/src/__tests__/workflow-config.spec.js`

**Interfaces:**
- Valid values are `none`, `edit_existing`, `upload`, and `edit`; legacy `view` remains read-only when read from old data but is not offered for new saves.
- `can_edit_files` is true for `edit_existing` and `edit`; `can_upload_files` is true only for `upload` and `edit`.

- [ ] **Step 1: Add failing permission tests.**

  Add backend tests asserting `edit_existing` allows editor sessions and file saves but rejects new uploads, while `upload` allows uploads but not editing; add frontend source tests requiring the new label and excluding the old “仅查看” option.

- [ ] **Step 2: Run focused tests and verify failure.**

  Run `python -m pytest backend/tests/test_inquiry_files.py backend/tests/test_inquiry_workflow.py -q` and `npm.cmd test -- --run src/__tests__/workflow-config.spec.js` from `E:\damo\frontend`.

  Expected: FAIL because `edit_existing` is not accepted yet.

- [ ] **Step 3: Update backend permission gates.**

  Allow `edit_existing` in config validation and editor-session checks, keep it out of upload permission sets, include it in attachment `can_edit`, and ensure file archiving and completion checks recognize it as a file-editing mode.

- [ ] **Step 4: Update the configuration and detail UI.**

  Render “允许在线编辑” as a separate radio value, retain “允许上传” and “上传和在线编辑”, hide the old “仅查看” option, and remove “系统自动” from the completion-mode controls.

- [ ] **Step 5: Run focused tests and verify the permission matrix.**

  Run the backend and frontend commands from Step 2.

  Expected: PASS; an edit-only node has no upload button but existing files expose online edit.

### Task 4: Refactor the workflow configuration page into phase dropdowns and direct node saves

**Files:**
- Modify: `frontend/src/api/config.js`
- Modify: `frontend/src/pages/WorkflowConfigPage.vue`
- Modify: `frontend/src/__tests__/management-pages.spec.js`
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`
- Create or Modify: `frontend/src/__tests__/workflow-config.spec.js`

**Interfaces:**
- The page loads node rules from `GET /admin/config/stages` and saves only the selected rule through `PUT /admin/config/stages/{stage_code}`.
- The left catalogue starts with six collapsed phase rows; clicking a phase toggles its child nodes, and clicking a node loads its editor.

- [ ] **Step 1: Add failing UI source tests.**

  Assert the page has phase grouping and expanded-state handling, calls the node-level API, has one-node save behavior, removes version/draft/publish controls, removes “系统自动” and “待接入”, and includes “允许在线编辑”.

- [ ] **Step 2: Run the focused frontend tests and verify failure.**

  Run `npm.cmd test -- --run src/__tests__/workflow-config.spec.js src/__tests__/management-pages.spec.js src/__tests__/frontend-fixes.spec.js` from `E:\damo\frontend`.

  Expected: FAIL because the page still uses versioned draft/publish state and an always-expanded menu.

- [ ] **Step 3: Implement the direct-save API helpers.**

  Replace version API helpers with `getStageConfigs` and `updateStageConfig`, preserving the existing user and SLA helpers.

- [ ] **Step 4: Implement phase dropdown state and node editor.**

  Group rules by `parent_node_id`, initialize all phase keys closed, render phase rows before child nodes, preserve the selected node across reloads, and save only the current node with success/error feedback.

- [ ] **Step 5: Remove obsolete page sections and labels.**

  Remove version summary, draft/publish actions, ERP pending alert, “系统自动”, and “待接入”; keep the ERP synchronization mode as a normal enabled option.

- [ ] **Step 6: Run focused frontend tests and inspect the generated page.**

  Run the commands from Step 2 and open `/workflow-config` after login to verify collapsed phases, node selection, single-node saving, and immediate reload.

### Task 5: Rename ERP placeholder status and clean related copy

**Files:**
- Modify: `backend/app/workflow/inquiry_stages.py`
- Modify: `frontend/src/components/ContinuousFlow.vue`
- Modify: `backend/app/admin/routes.py`
- Modify: `frontend/src/pages/DashboardPage.vue`
- Test: `backend/tests/test_order_flow_configuration.py`
- Test: `frontend/src/__tests__/continuous-flow.spec.js`
- Test: `frontend/src/__tests__/dashboard-overview.spec.js`

**Interfaces:**
- ERP-backed stages use an integrated ERP status source, not `erp_placeholder`.
- Static “待接入” and “ERP 占位” copy is removed; actual sync failures remain visible through existing error fields.

- [ ] **Step 1: Add failing copy/status tests.**

  Update tests to expect the integrated ERP status source and assert that configuration and flow components contain neither “待接入” nor “ERP 占位”.

- [ ] **Step 2: Run focused tests and verify failure.**

  Run `python -m pytest backend/tests/test_order_flow_configuration.py -q` and `npm.cmd test -- --run src/__tests__/continuous-flow.spec.js src/__tests__/dashboard-overview.spec.js`.

  Expected: FAIL on the old placeholder status and copy.

- [ ] **Step 3: Update the stable ERP status source and visible text.**

  Change ERP stages to the integrated status source, remove pending warnings and placeholder labels, and keep the dashboard’s actual sync error metric without describing ERP as disconnected.

- [ ] **Step 4: Run focused tests.**

  Re-run the commands from Step 2 and expect PASS.

### Task 6: Full verification, Docker rebuild, and one implementation commit

**Files:**
- Verify only; no additional implementation files unless a test exposes a required correction.

- [ ] **Step 1: Run the complete backend suite.**

  Run `python -m pytest backend/tests -q` from `E:\damo`.

- [ ] **Step 2: Run the complete frontend suite and production build.**

  Run `npm.cmd test -- --run` and `npm.cmd run build` from `E:\damo\frontend`.

- [ ] **Step 3: Rebuild the frontend and backend containers.**

  Run `docker compose -f docker-compose.yml up -d --build frontend backend` from `E:\damo` and verify both containers start.

- [ ] **Step 4: Run final checks.**

  Run `git diff --check` and `git status --short`; confirm only files belonging to this task are staged and the pre-existing ERP modifications remain unstaged.

- [ ] **Step 5: Create the single implementation commit.**

  Stage only the implementation, migration, tests and plan files for this task, then run `git commit -m "改为节点级流程配置并修正流转权限"`.

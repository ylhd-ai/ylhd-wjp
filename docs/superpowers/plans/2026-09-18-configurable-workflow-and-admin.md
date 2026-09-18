# 可配置流程与后台管理 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让管理员通过全局流程版本配置固定节点的处理、跳转、驳回和资料规则，并独立维护节点时限/提醒；订单按创建时版本流转，企微真实联通延后。

**Architecture:** 固定的 `STAGES` 仅提供稳定节点目录和阶段归属。新增版本化规则快照，订单在创建时绑定已发布版本，运行时服务只读取该快照决定权限和可操作范围。时限/提醒规则按节点单独保存，调度器按订单进入节点时间与当前规则计算并去重记录；通知仍只进入现有 outbox，不调用真实企微。

**Tech Stack:** Python 3.12、FastAPI、Pydantic v2、SQLAlchemy AsyncSession、Alembic、Vue 3 Composition API、Naive UI、Vitest、unittest、Docker Compose。

## Global Constraints

- 六阶段与现有 `stage_code` 目录固定；管理员不能新增、删除或排序节点。
- 一次发布代表整套流程规则的全局版本，绝不单节点发布；新订单绑定最新已发布版本，在途订单保持原版本。
- 节点时限与提醒不属于流程版本；规则变更立即作用于未完成订单，已成功发送的相同提醒绝不补发。
- 不接入真实 ERP、企业微信 OAuth、通讯录同步或消息发送；企微页面仅展示前置条件和“待接入”。
- CorpID、AgentId、Secret 等敏感数据只来自环境变量，不能落库、返回 API、写日志或显示在页面。
- 所有管理员配置接口使用 `require_admin`；完成、驳回、跳转、文件操作必须在后端读取订单绑定规则后校验。
- 本仓库要求一个用户任务一次性提交：本计划中的中间任务不得单独提交，最终验证通过后只提交本任务文件。

---

## File Structure

- Create: `backend/app/workflow/config_models.py` — 流程版本、节点规则、规则处理人、时限规则、提醒日志 ORM 模型。
- Create: `backend/app/workflow/config_service.py` — 草稿、发布、快照、全局图校验及运行时规则查询。
- Create: `backend/app/workflow/reminder_service.py` — 时限计算、提醒去重、提醒日志与 outbox 入队。
- Create: `backend/app/db/migrations/versions/015_add_configurable_workflow.py` — 新表、订单版本/节点进入时间、历史版本字段和安全数据迁移。
- Modify: `backend/app/orders/models.py` — `Order.workflow_version_id`、`Order.current_stage_entered_at`、`OrderHistory.workflow_version_id`。
- Modify: `backend/app/orders/service.py` — 以版本规则替代固定完成/驳回/文件权限判断。
- Modify: `backend/app/orders/schemas.py`、`backend/app/orders/routes.py` — 目标节点请求体、订单详情可操作范围和文件权限响应。
- Modify: `backend/app/orders/files.py` — 上传、在线编辑和删除入口调用版本规则权限校验。
- Modify: `backend/app/admin/schemas.py`、`backend/app/admin/routes.py` — 全局流程草稿/发布、时限规则、提醒日志、企微待接入状态接口。
- Modify: `backend/app/main.py` — 启动/关闭提醒计算循环；不启动真实企微投递。
- Modify: `frontend/src/api/config.js`、`frontend/src/api/orders.js` — 管理与订单规则 API。
- Modify: `frontend/src/pages/WorkflowConfigPage.vue` — 版本化流程编辑器与每节点驳回范围。
- Create: `frontend/src/pages/ReminderConfigPage.vue` — 时限、提醒对象和日志页面。
- Modify: `frontend/src/pages/UserManagementPage.vue` — 人员启用/角色/节点权限，企微同步按钮改为待接入说明。
- Create: `frontend/src/pages/WeComIntegrationPage.vue` — 回调前置条件与只读环境状态。
- Modify: `frontend/src/pages/OrderDetailPage.vue` — 目标选择、完成并流转、驳回、资料入口随规则变化。
- Modify: `frontend/src/router/index.js`、`frontend/src/components/Layout.vue` — 管理后台导航与路由。
- Create: `backend/tests/test_configurable_workflow.py`、`backend/tests/test_reminder_service.py`。
- Modify: `backend/tests/test_order_flow_lifecycle.py`、`backend/tests/test_inquiry_files.py`、`frontend/src/__tests__/continuous-flow.spec.js`、`frontend/src/__tests__/frontend-fixes.spec.js`。

## Task 1: 版本化数据模型与迁移基础

**Files:**
- Create: `backend/app/workflow/config_models.py`
- Create: `backend/app/db/migrations/versions/015_add_configurable_workflow.py`
- Modify: `backend/app/orders/models.py`
- Create: `backend/tests/test_configurable_workflow.py`

**Interfaces:**
- Produces `WorkflowConfigVersion`, `WorkflowStageRule`, `WorkflowStageRuleAssignee`, `StageSlaRule`, `StageReminderLog`。
- Produces `Order.workflow_version_id: int`、`Order.current_stage_entered_at: datetime`、`OrderHistory.workflow_version_id: int | None`。

- [ ] **Step 1: 写失败测试：固定节点目录可生成完整初始版本**

```python
async def test_initial_version_has_a_rule_for_every_stage(self):
    version = await config_service.ensure_initial_published_version(db, admin)
    rules = await config_service.list_version_rules(db, version.id)
    self.assertEqual({stage.code for stage in STAGES}, {rule.stage_code for rule in rules})
    self.assertEqual("published", version.status)
```

- [ ] **Step 2: 写失败测试：历史订单绑定迁移后的版本字段**

```python
async def test_order_snapshot_keeps_workflow_version_and_entered_time(self):
    order = await make_order(db, workflow_version_id=version.id)
    self.assertEqual(version.id, order.workflow_version_id)
    self.assertIsNotNone(order.current_stage_entered_at)
```

- [ ] **Step 3: 确认失败**

Run: `cd backend && python -m unittest tests.test_configurable_workflow -v`

Expected: FAIL because workflow configuration models and service do not exist.

- [ ] **Step 4: 建立 ORM 模型**

在 `config_models.py` 创建以下模型：

```python
class WorkflowConfigVersion(Base):
    __tablename__ = "workflow_config_versions"
    id = Column(Integer, primary_key=True)
    version_no = Column(Integer, unique=True, nullable=False)
    status = Column(String(16), nullable=False)  # draft | published | archived
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    published_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    published_at = Column(DateTime, nullable=True)

class WorkflowStageRule(Base):
    __tablename__ = "workflow_stage_rules"
    id = Column(Integer, primary_key=True)
    workflow_version_id = Column(Integer, ForeignKey("workflow_config_versions.id", ondelete="CASCADE"), nullable=False)
    stage_code = Column(String(64), nullable=False)
    enabled = Column(Boolean, nullable=False, default=True)
    completion_modes = Column(String(64), nullable=False, default="manual")
    file_policy = Column(String(16), nullable=False, default="none")  # none | view | upload | edit
    requires_project_no = Column(Boolean, nullable=False, default=False)
    complete_targets_json = Column(Text, nullable=False, default="[]")
    reject_targets_json = Column(Text, nullable=False, default="[]")
    special_targets_json = Column(Text, nullable=False, default="{}")
    reminder_recipients_json = Column(Text, nullable=False, default="[]")

class WorkflowStageRuleAssignee(Base):
    __tablename__ = "workflow_stage_rule_assignees"
    id = Column(Integer, primary_key=True)
    stage_rule_id = Column(Integer, ForeignKey("workflow_stage_rules.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

class StageSlaRule(Base):
    __tablename__ = "stage_sla_rules"
    stage_code = Column(String(64), primary_key=True)
    limit_minutes = Column(Integer, nullable=False)
    calendar_mode = Column(String(16), nullable=False, default="natural")
    first_remind_minutes = Column(Integer, nullable=True)
    overdue_repeat_minutes = Column(Integer, nullable=True)
    recipient_types_json = Column(Text, nullable=False, default="[]")
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class StageReminderLog(Base):
    __tablename__ = "stage_reminder_logs"
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    stage_code = Column(String(64), nullable=False)
    reminder_type = Column(String(32), nullable=False)  # due | overdue
    trigger_at = Column(DateTime, nullable=False)
    recipients_json = Column(Text, nullable=False)
    outbox_id = Column(Integer, ForeignKey("notification_outbox.id"), nullable=True)
    created_at = Column(DateTime, server_default=func.now())
```

为 `WorkflowStageRule` 增加 `(workflow_version_id, stage_code)` 唯一约束，为提醒日志增加 `(order_id, stage_code, reminder_type, trigger_at)` 唯一约束。

- [ ] **Step 5: 编写迁移**

迁移 `015` 必须：

1. 创建上述五张表和索引；
2. 为 `orders` 增加非空 `workflow_version_id` 与 `current_stage_entered_at`，为 `order_history` 增加可空 `workflow_version_id`；
3. 创建版本 `1`，将 `STAGES` 的现有顺序转换为默认规则：启用全部节点；`allow_local_completion=True` 映射 `manual`；`allows_material_files=True` 映射 `edit`；`next_code` 映射单个完成目标；可跳过节点的下一节点映射到 `special_targets_json["skip"]`；已有 `OrderStageAssignee` 映射为版本 1 处理人；
4. 将所有已有订单绑定版本 1，`current_stage_entered_at` 回填为 `updated_at` 或 `created_at`；将已有历史的 `workflow_version_id` 回填为 1；
5. 使用可重复的查询先检查版本 1 是否已存在，避免同一数据库恢复时重复插入；降级先删除新增列再删除新增表。

- [ ] **Step 6: 确认通过**

Run: `cd backend && python -m unittest tests.test_configurable_workflow -v`

Expected: PASS.

## Task 2: 全局草稿、发布和运行时规则查询服务

**Files:**
- Create: `backend/app/workflow/config_service.py`
- Modify: `backend/tests/test_configurable_workflow.py`

**Interfaces:**

```python
async def get_published_version(db: AsyncSession) -> WorkflowConfigVersion: ...
async def get_or_create_draft(db: AsyncSession, admin: User) -> WorkflowConfigVersion: ...
async def replace_draft_rules(db: AsyncSession, draft: WorkflowConfigVersion, rules: list[StageRuleInput]) -> None: ...
async def publish_draft(db: AsyncSession, draft: WorkflowConfigVersion, admin: User) -> WorkflowConfigVersion: ...
async def get_order_stage_rule(db: AsyncSession, order: Order) -> RuntimeStageRule: ...
```

- [ ] **Step 1: 写失败测试：草稿复制已发布全局规则**

```python
async def test_first_draft_is_a_complete_copy_of_the_published_version(self):
    draft = await config_service.get_or_create_draft(db, admin)
    self.assertEqual("draft", draft.status)
    self.assertEqual(len(STAGES), len(await config_service.list_version_rules(db, draft.id)))
```

- [ ] **Step 2: 写失败测试：发布阻止无效全局图**

```python
async def test_publish_rejects_self_target_and_unreachable_enabled_rule(self):
    await config_service.replace_draft_rules(db, draft, rules_with_self_target())
    with self.assertRaisesRegex(ValueError, "自身"):
        await config_service.publish_draft(db, draft, admin)
```

- [ ] **Step 3: 写失败测试：订单运行时读取绑定版本而非最新版本**

```python
async def test_order_uses_its_bound_version_after_a_new_version_is_published(self):
    old_order = await make_order(db, workflow_version_id=published_v1.id)
    published_v2 = await publish_changed_v2(db, admin)
    rule = await config_service.get_order_stage_rule(db, old_order)
    self.assertEqual(published_v1.id, rule.workflow_version_id)
    self.assertNotEqual(published_v2.id, rule.workflow_version_id)
```

- [ ] **Step 4: 确认失败**

Run: `cd backend && python -m unittest tests.test_configurable_workflow.ConfigServiceTest -v`

Expected: FAIL because no draft/publish service exists.

- [ ] **Step 5: 最小实现**

实现以下约束：

- 草稿只能有一份；创建草稿时完整复制当前已发布版本的全部规则和处理人；
- 保存草稿只能替换完整规则集合，拒绝缺失/未知 `stage_code`；
- 发布前校验每个启用规则至少有一种完成方式；`manual` 节点至少一名启用处理人；所有目标在同版本启用；目标不等于来源；从 `inquiry_start` 遍历完成目标和特殊目标，所有启用节点必须可达；
- 发布时将旧 `published` 改为 `archived`，草稿改为 `published`，不修改任何订单绑定；
- `RuntimeStageRule` 将 JSON 解码为 `set[str]`，只暴露规则字段、有效处理人和版本 ID；
- 对 `workflow_version_id is None` 的旧订单，只在读取时使用已发布版本作为兼容回退；Task 1 迁移完成后新订单不得产生空值。

- [ ] **Step 6: 确认通过**

Run: `cd backend && python -m unittest tests.test_configurable_workflow.ConfigServiceTest -v`

Expected: PASS.

## Task 3: 管理后台配置 API 与人员权限接口

**Files:**
- Modify: `backend/app/admin/schemas.py`
- Modify: `backend/app/admin/routes.py`
- Modify: `backend/tests/test_configurable_workflow.py`

**Interfaces:**

```text
GET  /api/admin/workflow/versions
GET  /api/admin/workflow/draft
PUT  /api/admin/workflow/draft/rules
POST /api/admin/workflow/draft/publish
GET  /api/admin/workflow/versions/{version_id}
GET  /api/admin/sla-rules
PUT  /api/admin/sla-rules/{stage_code}
GET  /api/admin/reminder-logs
GET  /api/admin/wecom/status
```

- [ ] **Step 1: 写失败测试：非管理员不能读写配置**

```python
async def test_workflow_config_routes_require_admin(self):
    response = await client.get("/api/admin/workflow/draft", headers=viewer_headers)
    self.assertEqual(403, response.status_code)
```

- [ ] **Step 2: 写失败测试：规则更新是全量且原子**

```python
async def test_put_draft_rules_rejects_missing_stage_without_partial_save(self):
    before = await client.get("/api/admin/workflow/draft", headers=admin_headers)
    response = await client.put("/api/admin/workflow/draft/rules", json={"rules": partial_rules}, headers=admin_headers)
    self.assertEqual(422, response.status_code)
    after = await client.get("/api/admin/workflow/draft", headers=admin_headers)
    self.assertEqual(before.json()["rules"], after.json()["rules"])
```

- [ ] **Step 3: 定义 Pydantic v2 请求/响应模型**

在 `admin/schemas.py` 新增：

```python
class WorkflowStageRuleIn(BaseModel):
    stage_code: str
    enabled: bool
    completion_modes: list[Literal["manual", "erp", "automatic"]]
    file_policy: Literal["none", "view", "upload", "edit"]
    requires_project_no: bool = False
    assignee_user_ids: list[int]
    complete_target_stage_codes: list[str]
    reject_target_stage_codes: list[str]
    special_target_stage_codes: dict[str, list[str]] = {}
    reminder_recipients: list[Literal["assignee", "creator", "admin"]] = []

class WorkflowDraftOut(BaseModel):
    version_id: int
    version_no: int
    status: Literal["draft", "published", "archived"]
    rules: list[WorkflowStageRuleOut]

class StageSlaRuleIn(BaseModel):
    limit_minutes: int = Field(ge=1, le=525600)
    calendar_mode: Literal["natural", "working_day"]
    first_remind_minutes: int | None = Field(default=None, ge=0)
    overdue_repeat_minutes: int | None = Field(default=None, ge=1)
    recipient_types: list[Literal["assignee", "creator", "admin"]]
```

校验 `first_remind_minutes < limit_minutes`；若存在 `overdue_repeat_minutes`，至少一个提醒对象。

- [ ] **Step 4: 实现路由**

所有接口注入 `admin: User = Depends(require_admin)`。路由只做 Pydantic 校验、调用 `config_service`/`reminder_service`、`await db.commit()`、`model_validate()` 响应；将 `ValueError` 转为 409、未知版本/节点转为 404。不得沿用 `/config/transitions` 或审批多级配置接口。

`GET /wecom/status` 只返回：`integration_state="pending"`、`trusted_domain_required=True`、`https_required=True`、`callback_path="/api/auth/wecom/callback"`；不读取或返回任何 Secret。

- [ ] **Step 5: 调整人员管理返回值**

`AdminUserOut` 改为返回 `assigned_stage_codes: list[str]`，通过当前已发布版本规则聚合；`PUT /users/{id}` 仅允许管理员变更 `role`、`is_active`、`can_create_orders`。保留现有密码接口用于企微接入前的本地登录，不在企微待接入页提供同步或授权动作。

- [ ] **Step 6: 确认通过**

Run: `cd backend && python -m unittest tests.test_configurable_workflow.AdminWorkflowRoutesTest -v`

Expected: PASS.

## Task 4: 订单运行时权限、跳转、驳回与文件规则

**Files:**
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/files.py`
- Modify: `backend/tests/test_order_flow_lifecycle.py`
- Modify: `backend/tests/test_inquiry_files.py`

**Interfaces:**

```python
class StageAdvanceRequest(BaseModel):
    target_stage_code: str | None = None
    comment: str | None = Field(default=None, max_length=2000)

class StageRejectRequest(BaseModel):
    target_stage_code: str
    comment: str = Field(min_length=1, max_length=2000)

async def complete_configured_stage(db, order, user, target_stage_code, comment) -> Order: ...
async def reject_configured_stage(db, order, user, target_stage_code, comment) -> Order: ...
async def can_edit_inquiry_files(db, order, user) -> bool: ...
```

- [ ] **Step 1: 写失败测试：人工完成范围由订单版本规则决定**

```python
async def test_manual_complete_allows_only_rule_targets(self):
    order, handler = await make_order_at_stage(db, "bom_supplement", version_with_targets(["finance_reference_price"]))
    with self.assertRaisesRegex(ValueError, "目标"):
        await service.complete_configured_stage(db, order, handler, "contract_confirm", "")
    updated = await service.complete_configured_stage(db, order, handler, "finance_reference_price", "")
    self.assertEqual("finance_reference_price", updated.current_stage_code)
```

- [ ] **Step 2: 写失败测试：每个节点按配置允许驳回**

```python
async def test_reject_requires_configured_target_and_reason(self):
    order, handler = await make_order_at_stage(db, "material_kitting_confirmed", version_with_rejects(["plan_order_approved"]))
    with self.assertRaisesRegex(ValueError, "原因"):
        await service.reject_configured_stage(db, order, handler, "plan_order_approved", "")
    updated = await service.reject_configured_stage(db, order, handler, "plan_order_approved", "资料不齐")
    self.assertEqual("plan_order_approved", updated.current_stage_code)
```

- [ ] **Step 3: 写失败测试：文件入口由规则控制**

```python
async def test_file_edit_permission_uses_version_file_policy(self):
    order, handler = await make_order_at_stage(db, "contract_confirm", version_with_file_policy("none"))
    self.assertFalse(await service.can_edit_inquiry_files(db, order, handler))
```

- [ ] **Step 4: 实现运行时规则检查**

替换 `complete_inquiry_stage`、`reject_inquiry_stage`、`can_handle_current_inquiry_stage`、`can_reject_current_inquiry_stage` 和 `can_edit_inquiry_files` 对 `StageDefinition.allow_local_completion`、`next_code`、`allows_material_files`、`get_previous_material_stage` 的依赖：

- `manual` 不在 `completion_modes` 时拒绝人工完成；
- 处理人必须属于绑定规则，管理员可代处理；停用用户不能处理；
- 完成目标为空时结案，单目标可省略 `target_stage_code`，多目标必须显式选择；
- 驳回目标必须属于 `reject_target_stage_codes`，理由必填；
- 特殊操作（预留 `skip`）读取 `special_target_stage_codes["skip"]`，同样校验目标和理由；
- `file_policy` 为 `upload` 或 `edit` 才允许上传，只有 `edit` 允许在线编辑；`view` 只允许读取；
- 从任何目标进入新节点时写入 `current_stage_entered_at=datetime.utcnow()`；每条 `OrderHistory` 写入 `workflow_version_id` 和操作理由；
- `parent_node_id` 和显示名称仍从固定 `STAGES` 获取，不从请求体接受。

保留生命周期暂停/恢复/终止逻辑，但在所有流转前调用 `_ensure_order_is_active`。

- [ ] **Step 5: 调整订单 API 响应**

`OrderResponse` 新增：

```python
workflow_version_no: int | None = None
completion_target_stage_codes: list[str] = []
reject_target_stage_codes: list[str] = []
can_upload_files: bool = False
can_edit_files: bool = False
```

详情路由填充当前用户可见的目标范围；未授权用户只能看到订单状态，不能通过伪造目标执行操作。将 `POST /complete-stage` 改接收 `StageAdvanceRequest`，将 `POST /reject-stage` 改接收 `StageRejectRequest`，并在路由中准确映射 403、404、409。

- [ ] **Step 6: 确认通过**

Run: `cd backend && python -m unittest tests.test_order_flow_lifecycle tests.test_inquiry_files -v`

Expected: PASS.

## Task 5: 时限计算、提醒去重与后台任务

**Files:**
- Create: `backend/app/workflow/reminder_service.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/notifications/outbox.py`
- Create: `backend/tests/test_reminder_service.py`

**Interfaces:**

```python
async def evaluate_stage_reminders(db: AsyncSession, now: datetime) -> int: ...
async def run_stage_reminder_loop(interval_seconds: int = 60) -> None: ...
async def list_reminder_logs(db: AsyncSession, *, stage_code: str | None, page: int, page_size: int) -> tuple[list[StageReminderLog], int]: ...
```

- [ ] **Step 1: 写失败测试：时限改动立即影响在途订单**

```python
async def test_current_sla_recalculates_deadline_from_stage_entered_at(self):
    await save_sla(db, "bom_supplement", limit_minutes=240)
    order.current_stage_entered_at = now - timedelta(minutes=180)
    self.assertEqual(0, await reminder_service.evaluate_stage_reminders(db, now))
    await save_sla(db, "bom_supplement", limit_minutes=120)
    self.assertEqual(1, await reminder_service.evaluate_stage_reminders(db, now))
```

- [ ] **Step 2: 写失败测试：已发送提醒不补发**

```python
async def test_same_order_stage_and_trigger_is_sent_once_after_rule_change(self):
    first = await reminder_service.evaluate_stage_reminders(db, now)
    second = await reminder_service.evaluate_stage_reminders(db, now + timedelta(minutes=1))
    self.assertEqual(1, first)
    self.assertEqual(0, second)
```

- [ ] **Step 3: 实现提醒服务**

对每笔 `pending`/`in_progress` 订单：读取其 `current_stage_code` 当前 `StageSlaRule`，用 `current_stage_entered_at + limit_minutes` 计算截止时间。支持：

- 首次提醒：`current_stage_entered_at + first_remind_minutes`；
- 逾期提醒：截止时间及其后每个 `overdue_repeat_minutes`；
- `working_day` 在本阶段按自然日分钟实现并在 API 响应明确显示“工作日历待接入”，不能伪造法定节假日计算；
- 收件人由当前版本处理人、订单发起人、全部活跃管理员按 `recipient_types_json` 聚合并去重；
- 在创建 outbox 前插入唯一 `StageReminderLog`。发生唯一约束冲突时回滚该条并跳过，确保多进程或规则修改不重复提醒；
- 在 `content` 中标记 `simulated=true`，现阶段只使用 outbox 审计，不调用 `wecom.send_textcard`。

`main.py` 启动时创建 `stage_reminder_task`，关闭时 cancel 并 `gather`；循环每 60 秒独立创建 session、提交或回滚，日志不包含用户、Secret 或通知正文。

- [ ] **Step 4: 确认通过**

Run: `cd backend && python -m unittest tests.test_reminder_service -v`

Expected: PASS.

## Task 6: 管理后台前端与企微待接入页面

**Files:**
- Modify: `frontend/src/api/config.js`
- Modify: `frontend/src/pages/WorkflowConfigPage.vue`
- Create: `frontend/src/pages/ReminderConfigPage.vue`
- Modify: `frontend/src/pages/UserManagementPage.vue`
- Create: `frontend/src/pages/WeComIntegrationPage.vue`
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/components/Layout.vue`
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`

**Interfaces:**

```js
export const getWorkflowDraft = () => api.get('/admin/workflow/draft')
export const replaceWorkflowDraftRules = rules => api.put('/admin/workflow/draft/rules', { rules })
export const publishWorkflowDraft = () => api.post('/admin/workflow/draft/publish')
export const getSlaRules = () => api.get('/admin/sla-rules')
export const updateSlaRule = (stageCode, body) => api.put(`/admin/sla-rules/${stageCode}`, body)
export const getReminderLogs = params => api.get('/admin/reminder-logs', { params })
export const getWeComIntegrationStatus = () => api.get('/admin/wecom/status')
```

- [ ] **Step 1: 写失败测试：旧审批/PMC专用配置不再展示**

```js
it('renders versioned rules for every stage instead of PMC-only approval controls', () => {
  const source = read('../pages/WorkflowConfigPage.vue')
  expect(source).toContain('getWorkflowDraft')
  expect(source).toContain('publishWorkflowDraft')
  expect(source).toContain('reject_target_stage_codes')
  expect(source).not.toContain('NodeTransitionsEditor')
  expect(source).not.toContain('pmcStageAssignees')
  expect(source).not.toContain('立即同步')
})
```

- [ ] **Step 2: 写失败测试：企微页面不暴露或编辑密钥**

```js
it('renders WeCom prerequisites without secrets or a sync action', () => {
  const source = read('../pages/WeComIntegrationPage.vue')
  expect(source).toContain('待接入')
  expect(source).toContain('HTTPS')
  expect(source).not.toMatch(/Secret|CorpSecret|AgentSecret/)
  expect(source).not.toContain('同步企微用户')
})
```

- [ ] **Step 3: 重建流程版本页**

`WorkflowConfigPage.vue` 使用 Composition API：顶部显示已发布版本号、草稿状态、保存草稿/发布按钮和校验错误。左侧按 `stage.parent_node_id` 分组固定目录，右侧编辑选中节点：启用开关、完成方式多选、处理人多选、文件策略、完成跳转目标多选、驳回范围多选、特殊跳转目标、提醒对象。保存调用全量 `replaceWorkflowDraftRules`；发布后重新加载草稿。所有异步调用显示 loading、success 和后端 `detail` 错误。

- [ ] **Step 4: 新增时限与提醒页**

`ReminderConfigPage.vue` 以可筛选表格展示固定节点，每行编辑时限、自然日/工作日、首次提醒、逾期频率、提醒对象；保存某一规则后刷新行数据。下方分页展示提醒日志，显示订单询案号、节点、触发类型、收件人数、创建时间、outbox 状态。工作日模式显示“法定节假日历待接入，当前按自然日计算”提示。

- [ ] **Step 5: 调整人员和企微页**

人员编辑弹窗展示角色、启用状态、录入权限和“当前已发布版本负责节点”（只读）；删除“同步企微用户”和密码重置入口中的企微暗示。新增 `WeComIntegrationPage.vue`，只显示可信域名/HTTPS/回调路径前置要求与接口返回的 `pending` 状态，不提供 Secret 输入框、同步按钮或真实授权按钮。

新增 `/reminder-config` 和 `/wecom-integration` 管理员路由，并在 `buildMenuOptions()` 的“后台管理”分组中加入“时限与提醒”“企微接入”。

- [ ] **Step 6: 确认通过**

Run: `cd frontend && npm test -- --run src/__tests__/frontend-fixes.spec.js`

Expected: PASS.

## Task 7: 订单详情前端交互与回归验证

**Files:**
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/__tests__/continuous-flow.spec.js`
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js`

**Interfaces:**

```js
export function completeConfiguredStage(id, payload) { return api.post(`/orders/${id}/complete-stage`, payload) }
export function rejectConfiguredStage(id, payload) { return api.post(`/orders/${id}/reject-stage`, payload) }
```

- [ ] **Step 1: 写失败测试：详情页只按接口范围显示动作**

```js
it('uses configured target arrays instead of fixed previous-stage logic', () => {
  const source = read('../pages/OrderDetailPage.vue')
  expect(source).toContain('completion_target_stage_codes')
  expect(source).toContain('reject_target_stage_codes')
  expect(source).toContain('完成并流转')
  expect(source).toContain('驳回理由')
  expect(source).not.toContain('get_previous_material_stage')
})
```

- [ ] **Step 2: 实现完成/驳回对话框**

完成动作：没有目标时隐藏；一个目标直接调用；多个目标弹出选择框。驳回动作：只有 `can_reject_stage=true` 且数组非空才显示，选择目标与填写理由均为必填。文件上传和在线编辑入口分别使用 `can_upload_files`、`can_edit_files`，不再按“询案/ERP”阶段名称决定显示。所有提交完成后刷新订单、历史和资料列表；失败展示 API `detail`。

- [ ] **Step 3: 确认通过**

Run: `cd frontend && npm test -- --run src/__tests__/continuous-flow.spec.js src/__tests__/frontend-fixes.spec.js`

Expected: PASS.

## Task 8: 迁移、全量验证、部署与单次提交

**Files:**
- Modify: `docs/superpowers/specs/2026-09-18-configurable-workflow-and-admin-design.md`（如实现中发现必须澄清的已确认行为）
- Modify: `docs/superpowers/plans/2026-09-18-configurable-workflow-and-admin.md`（勾选实际完成步骤和记录验证结果）

- [ ] **Step 1: 迁移验证**

Run: `docker compose -f docker-compose.yml exec backend alembic upgrade head`

Expected: revision `015` 成功，已有订单均有 `workflow_version_id`，版本 1 完整覆盖固定节点。

Run: `docker compose -f docker-compose.yml exec backend alembic downgrade 014 && docker compose -f docker-compose.yml exec backend alembic upgrade head`

Expected: 可降级、再升级且不产生重复版本/规则数据。

- [ ] **Step 2: 后端回归**

Run: `cd backend && python -m unittest discover -s tests -v`

Expected: PASS；无真实企业微信网络调用。

- [ ] **Step 3: 前端回归与构建**

Run: `cd frontend && npm test && npm run build`

Expected: PASS；构建完成。

- [ ] **Step 4: 部署验证**

Run: `docker compose -f docker-compose.yml up -d --build backend frontend`

Expected: `damo-backend`、`damo-frontend` 健康运行，`http://127.0.0.1/` 返回 HTTP 200。

手工验收：管理员创建草稿、修改两个不同阶段规则、一次发布；创建新订单确认绑定新版本；旧订单保持旧版本；修改 SLA 后已进入节点订单按新时间计算；重复执行提醒评估不新增相同日志；企微页无密钥和真实接入操作。

- [ ] **Step 5: 差异检查与单次提交**

Run: `git diff --check && git status --short`

Expected: 无空白错误；只暂存本任务的迁移、后端、前端、测试、设计和计划文件，不能包含现有根目录未跟踪的金融 API 文档。

Run:

```bash
git add backend/app/workflow/config_models.py backend/app/workflow/config_service.py backend/app/workflow/reminder_service.py backend/app/db/migrations/versions/015_add_configurable_workflow.py backend/app/orders/models.py backend/app/orders/service.py backend/app/orders/routes.py backend/app/orders/schemas.py backend/app/orders/files.py backend/app/admin/schemas.py backend/app/admin/routes.py backend/app/main.py backend/app/notifications/outbox.py backend/tests/test_configurable_workflow.py backend/tests/test_reminder_service.py backend/tests/test_order_flow_lifecycle.py backend/tests/test_inquiry_files.py frontend/src/api/config.js frontend/src/api/orders.js frontend/src/pages/WorkflowConfigPage.vue frontend/src/pages/ReminderConfigPage.vue frontend/src/pages/UserManagementPage.vue frontend/src/pages/WeComIntegrationPage.vue frontend/src/pages/OrderDetailPage.vue frontend/src/router/index.js frontend/src/components/Layout.vue frontend/src/__tests__/continuous-flow.spec.js frontend/src/__tests__/frontend-fixes.spec.js docs/superpowers/specs/2026-09-18-configurable-workflow-and-admin-design.md docs/superpowers/plans/2026-09-18-configurable-workflow-and-admin.md
git commit -m "功能：实现可配置流程后台管理"
```

Expected: 一次中文提交成功；不执行 `git push`。

## Plan Self-Review

- **规格覆盖：** Task 1–4 实现全局版本、节点规则、权限、驳回范围、文件规则和审计；Task 5 实现独立且立即生效的时限/提醒；Task 6 实现人员、流程、提醒、企微待接入页面；Task 7 实现订单详情动作；Task 8 覆盖迁移、测试、构建、部署和单次提交。
- **边界覆盖：** 全部规则依赖订单快照，SLA 独立且去重；真实 ERP/企微、Secret 和动态节点目录均被明确排除。
- **一致性：** `WorkflowConfigVersion`、`WorkflowStageRule`、`workflow_version_id`、`StageSlaRule` 和 `StageReminderLog` 在模型、服务、路由、前端和测试中使用同一命名。
- **占位扫描：** 本计划不存在未定义的占位内容或待补充实现步骤。

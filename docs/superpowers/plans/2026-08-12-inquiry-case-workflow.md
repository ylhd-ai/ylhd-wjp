# 询案附件流转与在线编辑 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将订单录入改造成以询案号、客户名称和附件为核心的询案发起流程，支持资料小节点流转、Excel 在线确认保存，以及下 ERP 订单时的文件归档。

**Architecture:** 保留既有 1–6 大审批节点和审批层级快照。新增独立的阶段编码来表示询案及资料处理小节点，附件使用“逻辑文件 + 不可变版本”的关系模型保存元数据，实际文件位于宿主机 E 盘挂载目录。OnlyOffice 只通过带签名的后端地址读取和保存 `.xlsx`，不直接暴露宿主机文件系统。

**Tech Stack:** FastAPI、SQLAlchemy/Alembic、MySQL、Vue 3、Naive UI、Vitest、unittest、Docker Compose、OnlyOffice Document Server。

## Global Constraints

- 大审批节点 ID 1–6、现有审批记录和审批层级配置保持兼容。
- 新询案仅填写客户名称、询案号、至少一个附件；立项号仅在“补充立项单”阶段填写且为流转必填项。
- 当前资料节点的配置处理人可上传和编辑；原上传人可删除；观察者只读。
- `.xlsx` 支持网页在线编辑和手动确认保存；其他文件仅上传、下载、查看。
- 暂存目录为 `E:\数据文件\询案暂存\{询案号}`，归档目录为 `E:\最终的共享文件\{询案号}\归档版本-N`。
- 每次进入“下ERP订单”均生成新归档快照，不覆盖旧快照。

---

### Task 1: 询案、资料阶段与附件数据模型

**Files:**
- Modify: `backend/app/orders/models.py`
- Modify: `backend/app/workflow/level_models.py`
- Create: `backend/app/db/migrations/versions/008_add_inquiry_workflow_files.py`
- Modify: `backend/app/db/migrations/env.py`
- Test: `backend/tests/test_inquiry_workflow.py`

**Interfaces:**
- Produces `Order.inquiry_no`, `Order.project_no`, `Order.current_stage_code`.
- Produces `InquiryFile`, `InquiryFileVersion`, `InquiryFileEvent`, `OrderStageAssignee`, `OrderArchive`.
- Produces stage codes `inquiry_start`, `bom_supplement`, `final_price_confirm`, `drawing_email_upload`, `drawing_confirm`, `customer_order`, `project_form_submit`, `project_form_supplement`, `rd_material_confirm`, `erp_order`.

- [ ] **Step 1: Write failing model and migration tests**

```python
async def test_new_inquiry_defaults_to_inquiry_start_and_keeps_project_number_empty():
    order = await create_inquiry(session, inquiry_no="XJ-001", customer_name="客户A", files=[upload])
    assert order.current_stage_code == "inquiry_start"
    assert order.project_no is None
```

- [ ] **Step 2: Run the focused test and verify it fails because the new fields and factory do not exist.**

Run: `python -m unittest backend.tests.test_inquiry_workflow -v`

- [ ] **Step 3: Add the SQLAlchemy models and Alembic migration.**

```python
class InquiryFile(Base):
    __tablename__ = "inquiry_files"
    id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    original_name = Column(String(255), nullable=False)
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    current_version_id = Column(Integer, nullable=True)
    deleted_at = Column(DateTime, nullable=True)

class InquiryFileVersion(Base):
    __tablename__ = "inquiry_file_versions"
    id = Column(Integer, primary_key=True)
    file_id = Column(Integer, ForeignKey("inquiry_files.id", ondelete="CASCADE"), nullable=False)
    version_no = Column(Integer, nullable=False)
    relative_path = Column(String(512), nullable=False)
    stage_code = Column(String(64), nullable=False)
    saved_by = Column(Integer, ForeignKey("users.id"), nullable=False)
```

Migration adds nullable inquiry/project/stage columns for historical rows, then indexes `inquiry_no`; it does not drop `product_desc`, `amount` or `delivery_date`.

- [ ] **Step 4: Run model tests and Alembic upgrade on an empty test database.**

Run: `python -m unittest backend.tests.test_inquiry_workflow -v`

- [ ] **Step 5: Commit the model and migration unit.**

### Task 2: 阶段状态机与节点处理人配置

**Files:**
- Create: `backend/app/workflow/inquiry_stages.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/admin/routes.py`
- Modify: `backend/app/admin/schemas.py`
- Modify: `frontend/src/pages/WorkflowConfigPage.vue`
- Modify: `frontend/src/api/config.js`
- Test: `backend/tests/test_inquiry_workflow.py`

**Interfaces:**
- `get_stage(code) -> StageDefinition` returns label, parent node and next stage.
- `complete_inquiry_stage(db, order, user) -> Order` checks assignee and required data.
- `set_project_no(db, order, user, project_no) -> Order` only succeeds at `project_form_supplement`.

- [ ] **Step 1: Write failing service tests for stage order, assignee access and required project number.**

```python
async def test_project_form_supplement_cannot_complete_without_project_no():
    order.current_stage_code = "project_form_supplement"
    await assert_raises(ValueError, complete_inquiry_stage, session, order, stage_approver)

async def test_non_assignee_cannot_complete_current_stage():
    await assert_raises(PermissionError, complete_inquiry_stage, session, order, unrelated_approver)
```

- [ ] **Step 2: Run the focused tests and verify expected failures.**

Run: `python -m unittest backend.tests.test_inquiry_workflow.InquiryStageTests -v`

- [ ] **Step 3: Implement stage definitions and transition service.**

`complete_inquiry_stage` writes an `OrderHistory` event with `action="stage_complete"`, records `from_stage_code` and `to_stage_code`, and activates the existing level approval only when entering `customer_order` or `erp_order`. The existing integer `current_node_id` remains the enclosing large node ID.

- [ ] **Step 4: Add administrator CRUD for each stage's assignee list and expose it in workflow configuration.**

The UI must label these users “资料处理人”，not “审批层级”，and must not create a level-approval record when a small stage completes.

- [ ] **Step 5: Run backend service tests and frontend configuration tests.**

Run: `python -m unittest backend.tests.test_inquiry_workflow -v`

Run: `npm.cmd test -- --run frontend/src/__tests__/approval-workflow.spec.js`

- [ ] **Step 6: Commit the stage-state unit.**

### Task 3: 附件暂存、版本、权限与归档服务

**Files:**
- Create: `backend/app/orders/files.py`
- Modify: `backend/app/orders/service.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/schemas.py`
- Modify: `backend/app/config.py`
- Test: `backend/tests/test_inquiry_files.py`

**Interfaces:**
- `store_uploaded_file(order, upload, user, stage_code) -> InquiryFileVersion`
- `can_edit_file(order, user) -> bool`
- `delete_inquiry_file(file, user) -> None`
- `archive_inquiry_folder(order, actor) -> OrderArchive`

- [ ] **Step 1: Write failing file permission and archive tests.**

```python
async def test_only_original_uploader_can_delete_a_file():
    file = await store_uploaded_file(order, upload, uploader, "bom_supplement")
    await assert_raises(PermissionError, delete_inquiry_file, file, other_stage_assignee)

async def test_erp_entry_creates_incrementing_archive_snapshot(tmp_path):
    assert (await archive_inquiry_folder(order, actor)).archive_version == 1
    assert (await archive_inquiry_folder(order, actor)).archive_version == 2
```

- [ ] **Step 2: Run the focused tests and verify they fail.**

Run: `python -m unittest backend.tests.test_inquiry_files -v`

- [ ] **Step 3: Implement safe filesystem helpers.**

Use `Path.resolve()` and verify every generated destination is beneath the configured staging/archive root. Validate inquiry numbers with `^[A-Za-z0-9_-]{1,64}$`; permit `.xlsx`, `.pdf`, `.docx`, `.png`, `.jpg`, `.jpeg`, `.zip`; limit one file to 20 MiB and one inquiry to 10 live files.

- [ ] **Step 4: Add multipart upload/list/download/delete endpoints and file-event auditing.**

`POST /api/orders` accepts `customer_name`, `inquiry_no`, `files[]` as multipart form data. `DELETE /api/orders/{order_id}/files/{file_id}` soft-deletes only when `uploaded_by == current_user.id`. Download requires normal order detail access.

- [ ] **Step 5: Trigger archive creation on transition into `erp_order` and verify snapshot integrity.**

- [ ] **Step 6: Run focused tests and commit the file lifecycle unit.**

### Task 4: OnlyOffice online Excel edit and confirmed-save callback

**Files:**
- Modify: `docker-compose.yml`
- Modify: `frontend/nginx.conf`
- Modify: `backend/app/config.py`
- Create: `backend/app/orders/onlyoffice.py`
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/schemas.py`
- Modify: `frontend/src/api/orders.js`
- Create: `frontend/src/components/InquiryExcelEditor.vue`
- Test: `backend/tests/test_onlyoffice.py`
- Test: `frontend/src/__tests__/inquiry-editor.spec.js`

**Interfaces:**
- `GET /api/orders/{order_id}/files/{file_id}/editor-config` returns a signed OnlyOffice document config.
- `POST /api/orders/files/{file_id}/onlyoffice/callback` validates the OnlyOffice JWT and stores a new version for `status == 6` / `forcesavetype == 1`.
- `POST /api/orders/{order_id}/files/{file_id}/confirm-save` requests OnlyOffice `forcesave`.

- [ ] **Step 1: Write failing callback and editor component tests.**

```python
async def test_manual_confirm_callback_creates_a_confirmed_xlsx_version():
    response = await callback(status=6, forcesavetype=1, url=download_url)
    assert response == {"error": 0}
    assert await current_version(file) == 2
```

- [ ] **Step 2: Run tests and verify they fail because no editor endpoints/component exist.**

- [ ] **Step 3: Add the `onlyoffice` Compose service and reverse proxy.**

Use a pinned `onlyoffice/documentserver` image, `JWT_ENABLED=true`, a non-default `JWT_SECRET` supplied by environment, internal backend callback URLs, and `/onlyoffice/` reverse proxying. Add a health check before frontend startup is considered ready.

- [ ] **Step 4: Implement signed document URLs, callback verification and forced-save command.**

The frontend editor config enables `customization.forcesave=true`. “确认保存” invokes the backend command endpoint and shows success only after the callback records a confirmed version.

- [ ] **Step 5: Implement the editor dialog and distinguish `.xlsx` from normal attachments.**

- [ ] **Step 6: Run callback and component tests, then commit the OnlyOffice unit.**

### Task 5: 询案发起、订单详情与页面文案

**Files:**
- Modify: `frontend/src/pages/OrderCreatePage.vue`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/pages/OrderListPage.vue`
- Modify: `frontend/src/pages/EntryHistoryPage.vue`
- Modify: `frontend/src/components/Layout.vue`
- Modify: `frontend/src/components/OrderTable.vue`
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/router/index.js`
- Test: `frontend/src/__tests__/orders.spec.js`
- Test: `frontend/src/__tests__/history-pages.spec.js`

- [ ] **Step 1: Write failing UI tests for required inquiry fields and empty project number.**

```javascript
it('submits inquiry number, customer name, and attachments as FormData', async () => {
  await wrapper.find('[data-test="submit-inquiry"]').trigger('click')
  expect(createOrder).toHaveBeenCalledWith(expect.any(FormData))
})
```

- [ ] **Step 2: Run the focused tests and verify they fail.**

- [ ] **Step 3: Replace the create form with inquiry number, customer name and multi-file upload.**

Submit is disabled until all three conditions are met. The page title, menu and success messages say “询案发起”.

- [ ] **Step 4: Reduce order detail to the six approved fields and add attachment/version/editor panels.**

Project-number input is visible and enabled only for the current `project_form_supplement` assignee. The stage action button reads “资料完成并流转” for data stages and retains normal approval buttons for large nodes.

- [ ] **Step 5: Update lists/history tables to use inquiry number and customer name with legacy fallback to order number.**

- [ ] **Step 6: Run all frontend tests and production build, then commit the UI unit.**

### Task 6: 看板、通知、历史和历史订单兼容

**Files:**
- Modify: `backend/app/dashboard/queries.py`
- Modify: `backend/app/dashboard/schemas.py`
- Modify: `backend/app/dashboard/export.py`
- Modify: `backend/app/notifications/templates.py`
- Modify: `frontend/src/pages/DashboardPage.vue`
- Modify: `frontend/src/components/StatsCards.vue`
- Modify: `backend/tests/test_dashboard.py`

- [ ] **Step 1: Write failing dashboard tests asserting new inquiries do not enter delivery-risk queries.**

- [ ] **Step 2: Run the focused dashboard tests and verify failure.**

- [ ] **Step 3: Replace delivery-risk display for new inquiries with workflow/资料待补充 counters, retain legacy risk output for old records.**

- [ ] **Step 4: Use inquiry number in activity, notifications and export with `order_no` fallback.**

- [ ] **Step 5: Run backend dashboard tests, frontend tests and commit the compatibility unit.**

### Task 7: 用户初始化、数据清理与部署验证

**Files:**
- Create: `backend/scripts/reset_demo_orders_and_users.py`
- Modify: `README.md`
- Modify: `docker-compose.yml`
- Test: `backend/tests/test_inquiry_workflow.py`

- [ ] **Step 1: Write a dry-run test for the reset script.**

```python
def test_reset_plan_keeps_admin_and_boss_and_replaces_business_users():
    plan = build_reset_plan(existing_users)
    assert plan.keep_accounts == {"admin", "boss"}
    assert set(plan.upsert_accounts) == {"yz", "yf", "cw", "mc", "pc", "ywzg", "gczg", "gyzg", "zczg", "cgzg", "pzzg"}
```

- [ ] **Step 2: Run the test and verify failure.**

- [ ] **Step 3: Implement a two-step script: `--dry-run` prints exact counts; `--confirm-delete-orders` deletes only order-dependent rows in a transaction.**

The script must retain `admin` and `boss`, rename/reuse `user1..user3` for `yz/yf/cw`, upsert the remaining accounts, set role `approver`, active status and password hash for `123456`. It must never remove workflow configuration, users `admin`/`boss`, or unrelated tables.

- [ ] **Step 4: Run full automated verification before any production data mutation.**

Run backend tests, frontend tests, frontend production build, migration upgrade and OnlyOffice health check.

- [ ] **Step 5: Present the fresh dry-run counts and obtain explicit confirmation for the irreversible deletion.**

- [ ] **Step 6: Execute the confirmed reset, build containers, run browser flow test, and record evidence.**

Browser scenario: sign in as an authorized account; create inquiry with `.xlsx`; configure/enter an editable data stage; upload and online-edit/save the spreadsheet; verify a non-uploader cannot delete it; set required project number at “补充立项单”; complete stages into “下ERP订单”; verify an archive snapshot appears under `E:\最终的共享文件`.

- [ ] **Step 7: Commit the deployment/documentation unit with a Chinese summary.**

## Self-Review

- [x] 六个大审批节点和现有审批配置未被重编号。
- [x] 询案字段、附件版本、在线编辑、立项号必填、节点权限和归档均有对应任务。
- [x] 删除订单被放在完成自动验证和再次确认之后。
- [x] 用户保留规则明确为保留 `admin` 与 `boss`，其余业务账号按指定账号创建或更新。
- [x] 未使用待定实现项；角色到具体资料节点由管理员配置界面维护，而不是写死在初始化脚本中。

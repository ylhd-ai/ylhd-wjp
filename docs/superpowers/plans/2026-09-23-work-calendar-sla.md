# 工作日历与时限提醒 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. 本项目约定一个用户任务只产生一个最终中文提交；计划中的任务是测试检查点，不创建中间提交。

**Goal:** 为流程时限和提醒增加可配置的公司/部门工作日历，支持午休、双休、单休、大小周、节假日导入、手工维护和批量修改，并让提醒按有效工作时间计算。

**Architecture:** 新增独立的工作日历领域模型和 `work_calendar_service`，将每周工作区间、大小周轮换、日期例外和日历版本统一转换为有效时间区间。节点进入时创建 SLA 快照，冻结所用日历版本与截止时间；提醒扫描只读取快照，不在后台按最新配置覆盖历史时间。管理员接口负责日历、部门绑定、特殊日期导入/手工修改和批量应用，前端在“时限与提醒”下增加工作日历和节假日维护页。

**Tech Stack:** Python 3.12, FastAPI, Pydantic v2, async SQLAlchemy, Alembic, Vue 3 Composition API, Naive UI, Vitest, MySQL 8/SQLite test database.

## Global Constraints

- 默认时区为 `Asia/Shanghai`；默认工作时段为 `08:00–12:00` 和 `13:00–18:00`，午休不计时。
- 工作日历模板必须支持双休、单休和大小周；大小周由管理员配置生效日期和起始周类型。
- 法定节假日、调休和临时班次由管理员导入或手工维护，不依赖外部节假日接口。
- 日历修改默认只影响之后进入节点的订单；进行中节点必须通过明确的重算操作才更新。
- 历史 SLA 快照、提醒日志和审计记录不得因日历修改被覆盖或删除。
- 后端负责权限、校验和业务计算；前端不得单独决定时限是否到期。
- 所有数据库结构变化必须新增 Alembic migration；迁移必须兼容已有数据。
- 不保存或返回 ERP、企微密码和 Token；本任务不接入新的外部服务。
- 不创建中间 Git 提交；代码、测试、迁移、文档和前端修改全部验证后只做一次中文摘要提交。

---

### Task 1: 工作日历领域模型与有效时间计算

**Files:**
- Create: `backend/app/workflow/calendar_models.py` — 工作日历、周时段、日期例外、部门绑定、SLA 快照模型。
- Create: `backend/app/workflow/calendar_service.py` — 日历解析、有效区间、工作分钟加法、模板与例外校验。
- Modify: `backend/app/auth/models.py` — 增加用户所属部门字段。
- Modify: `backend/app/workflow/config_models.py` — 为流程节点增加可选责任部门/专用日历字段。
- Create: `backend/tests/test_work_calendar_service.py` — 纯业务时间计算测试。

**Interfaces:**
- `calendar_service.add_working_minutes(start: datetime, minutes: int, calendar: CalendarSnapshot) -> datetime`。
- `calendar_service.working_minutes_between(start: datetime, end: datetime, calendar: CalendarSnapshot) -> int`。
- `calendar_service.resolve_calendar(db: AsyncSession, stage_code: str, user_id: int | None = None) -> CalendarSnapshot`。
- `CalendarSnapshot` 至少包含 `calendar_id`、`version`、`timezone`、周时段、大小周规则和日期例外的不可变数据。

- [ ] **Step 1: 写失败测试**

```python
def test_add_working_minutes_skips_lunch_and_weekend():
    calendar = weekday_calendar("Asia/Shanghai", [(8, 12), (13, 18)])
    start = datetime(2026, 9, 18, 11, 30)
    assert add_working_minutes(start, 90, calendar) == datetime(2026, 9, 18, 14, 30)

def test_double_rest_skips_saturday_and_sunday():
    calendar = double_rest_calendar()
    start = datetime(2026, 9, 18, 17, 30)
    assert add_working_minutes(start, 120, calendar) == datetime(2026, 9, 21, 9, 30)

def test_single_rest_counts_saturday():
    calendar = single_rest_calendar()
    start = datetime(2026, 9, 18, 17, 30)
    assert add_working_minutes(start, 120, calendar) == datetime(2026, 9, 19, 9, 30)

def test_big_small_week_uses_configured_anchor_week():
    calendar = big_small_calendar(anchor_date=date(2026, 9, 21), anchor_is_big_week=True)
    assert working_minutes_between(datetime(2026, 9, 26, 8), datetime(2026, 9, 26, 18), calendar) == 540
    assert working_minutes_between(datetime(2026, 10, 3, 8), datetime(2026, 10, 3, 18), calendar) == 0

def test_holiday_and_makeup_day_override_weekly_schedule():
    calendar = double_rest_calendar(exceptions={
        date(2026, 10, 1): [],
        date(2026, 10, 10): [(time(8), time(12)), (time(13), time(18))],
    })
    assert working_minutes_between(datetime(2026, 10, 1, 8), datetime(2026, 10, 1, 18), calendar) == 0
    assert working_minutes_between(datetime(2026, 10, 10, 8), datetime(2026, 10, 10, 18), calendar) == 540
```

- [ ] **Step 2: 运行失败测试**

Run: `python -m unittest backend/tests/test_work_calendar_service.py -v`

Expected: FAIL because the calendar service and snapshot types do not exist yet.

- [ ] **Step 3: 实现最小领域模型和算法**

实现以下稳定编码：`weekly`、`big_small_week` 两种周规则；日期例外使用 `closed`、`workday`、`custom` 三种类型。工作时段统一使用半开区间 `[start, end)`，跨午休时拆成多个区间。大小周使用 `anchor_date` 所在周作为第 0 周，通过整周差的奇偶计算周六是否工作。所有 datetime 在计算前转换到日历时区，返回无时区数据库兼容的本地时间。

- [ ] **Step 4: 运行测试并补充边界**

Run: `python -m unittest backend/tests/test_work_calendar_service.py -v`

Expected: all calendar arithmetic tests pass, including exact 12:00/13:00 边界、周末跨越、节假日覆盖和大小周轮换。

### Task 2: 数据库迁移与管理员工作日历 API

**Files:**
- Create: `backend/app/db/migrations/versions/026_add_work_calendars.py` — 创建部门、日历、周时段、日期例外和 SLA 快照表，并增加用户/流程规则字段。
- Modify: `backend/app/auth/models.py` — 映射 `department_id`。
- Create: `backend/app/admin/calendar_schemas.py` — 日历、部门绑定、日期导入和批量修改 Pydantic 模型。
- Create: `backend/app/admin/calendar_service.py` — 管理员日历 CRUD、导入校验、批量应用与审计。
- Modify: `backend/app/admin/routes.py` — 注册 `/api/admin/work-calendars`、`/departments`、`/calendar-exceptions` 和批量接口。
- Modify: `backend/tests/test_workflow_admin_api.py` — 增加权限、模板、手工日期和批量修改 API 测试。

**Interfaces:**
- `GET /api/admin/work-calendars`：返回公司默认日历、模板、绑定部门和版本。
- `POST /api/admin/work-calendars`：创建或复制日历模板。
- `PUT /api/admin/work-calendars/{calendar_id}`：修改周规则、时段和大小周起始配置。
- `POST /api/admin/work-calendars/{calendar_id}/exceptions/import`：上传年度 CSV/XLSX 并返回校验预览。
- `POST /api/admin/calendar-exceptions`、`PUT /api/admin/calendar-exceptions/{id}`、`POST /api/admin/calendar-exceptions/{id}/disable`：手工新增、修改和停用日期例外。
- `POST /api/admin/work-calendars/bulk-apply`：批量将日历模板绑定到多个部门并指定生效日期。

- [ ] **Step 1: 写失败 API/迁移测试**

覆盖：普通用户和开发者管理员不能调用业务日历管理接口；管理员可读取和修改；重复日期、结束时间早于开始时间、大小周缺少生效日期、非法部门 ID 必须返回 422；导入记录可手工修改并保留来源；批量绑定写入一条管理员审计记录。

- [ ] **Step 2: 运行失败测试**

Run: `python -m unittest backend/tests/test_workflow_admin_api.py -v`

Expected: FAIL because routes, schemas, tables and department mapping are absent.

- [ ] **Step 3: 实现 migration、模型和服务**

迁移默认创建三套日历：双休、单休、大小周；默认日历为双休并使用 `08:00–12:00`、`13:00–18:00`。现有用户 `department_id` 允许为空，现有 SLA 配置保持兼容。导入采用“预览后发布”，每条例外保存 `source`、`import_batch_id`、`updated_by` 和 `is_active`，停用使用软停用。

- [ ] **Step 4: 实现路由权限和校验**

所有路由使用 `require_admin`；批量操作先验证全部部门和日历，再在一个事务中写入；失败时不写入部分绑定。手工修改已发布例外时写入 `AdminAuditLog`，不删除历史版本。

- [ ] **Step 5: 运行后端测试**

Run: `python -m unittest backend/tests/test_workflow_admin_api.py -v`

Expected: existing workflow admin tests plus calendar API tests pass.

### Task 3: SLA 快照与提醒服务接入工作时间

**Files:**
- Modify: `backend/app/workflow/config_models.py` — 映射 SLA 快照。
- Modify: `backend/app/workflow/reminder_service.py` — 使用日历快照生成截止、首次提醒和逾期重复时间。
- Modify: `backend/app/orders/service.py` 或实际节点进入服务 — 节点进入时创建快照。
- Modify: `backend/app/admin/schemas.py`、`backend/app/admin/routes.py` — 返回计时日历名称/版本和工作时间配置。
- Modify: `backend/tests/test_reminder_service.py` — 增加午休、周末、日历版本冻结和重复提醒测试。

**Interfaces:**
- `create_stage_sla_snapshot(db, order, stage_code, entered_at)`：按节点专用日历、责任部门日历、公司默认日历解析并保存快照。
- `_schedule_reminders(snapshot, now)`：仅用快照中的有效工作分钟计算提醒触发时间。

- [ ] **Step 1: 写失败提醒测试**

验证节点周五 17:30 进入后，双休日历的 120 工作分钟截止到周一 09:30；午休期间不产生提醒；修改 SLA 或部门日历后，已有快照的截止时间不变；自然时间模式仍保持原有 `timedelta` 计算。

- [ ] **Step 2: 运行失败测试**

Run: `python -m unittest backend/tests/test_reminder_service.py -v`

Expected: FAIL because current reminder service adds natural minutes and没有快照表。

- [ ] **Step 3: 实现快照创建和提醒计算**

新订单节点进入路径调用快照创建；重复进入同一节点按 `order_id + stage_code + entered_at` 幂等。后台扫描找不到快照时仅为历史数据按当时规则创建兼容快照，并记录审计/日志，不直接改变当前节点状态。`calendar_mode == "natural"` 保留旧逻辑；`working_day` 使用 `add_working_minutes`。

- [ ] **Step 4: 运行提醒测试**

Run: `python -m unittest backend/tests/test_reminder_service.py -v`

Expected: existing idempotency/terminal-order tests and new working-calendar tests pass.

### Task 4: 前端工作日历与节假日手工维护页面

**Files:**
- Modify: `frontend/src/api/config.js` — 增加工作日历、部门、例外日期、导入预览和批量应用 API。
- Modify: `frontend/src/pages/ReminderConfigPage.vue` — 增加“工作日历”和“节假日与批量调整”页签，保留节点时限页签。
- Modify: `frontend/src/__tests__/management-pages.spec.js` — 增加页面结构、手工编辑、导入和批量入口断言。
- Modify: `frontend/src/__tests__/frontend-fixes.spec.js` — 增加 API 路径和权限入口断言。

**Interfaces:**
- 页面展示公司工作时段 `08:00–12:00 / 13:00–18:00`、时区、双休/单休/大小周模板和部门绑定。
- 节假日页必须同时显示“导入年度日历”“新增特殊日期”“编辑”“停用”“批量修改时段”。
- 导入流程为选择文件、显示校验结果、预览差异、确认发布；失败时保留错误行和中文原因。

- [ ] **Step 1: 写失败前端测试**

断言页面包含“工作日历”“节假日与批量调整”“新增特殊日期”“导入年度日历”“批量修改时段”“来源”“编辑”“停用”，并断言页面向 `frontend/src/api/config.js` 中的管理员 API 发起请求。

- [ ] **Step 2: 运行失败测试**

Run: `npm.cmd run test -- src/__tests__/management-pages.spec.js src/__tests__/frontend-fixes.spec.js`

Expected: FAIL because the existing page only展示节点 SLA 和提醒日志。

- [ ] **Step 3: 实现页面和 API 调用**

使用现有 Naive UI 风格；工作日历页默认折叠节假日维护细节。手工修改弹窗必须提供日期、适用部门、类型、上午/下午时段、说明和保存；发布前显示影响范围确认。所有异步动作显示 loading、成功和中文失败信息。

- [ ] **Step 4: 运行前端测试和构建**

Run: `npm.cmd run test -- src/__tests__/management-pages.spec.js src/__tests__/frontend-fixes.spec.js`

Expected: focused tests pass.

Run: `npm.cmd run build`

Expected: production build succeeds.

### Task 5: 集成验证、文档和一次性提交

**Files:**
- Modify: `docs/superpowers/specs/2026-09-23-work-calendar-sla-design.md` — 记录已确认的时段、日历优先级、快照和管理员操作规则。
- Modify: `README.md` — 增加工作日历初始化、导入模板和验证说明。
- Modify: `backend/tests/test_work_calendar_service.py`, `backend/tests/test_workflow_admin_api.py`, `backend/tests/test_reminder_service.py` — 保持完整专项覆盖。

- [ ] **Step 1: 运行后端完整测试**

Run: `python -m unittest discover -s backend/tests -p 'test_*.py' -q`

Expected: all backend tests pass.

- [ ] **Step 2: 运行前端完整测试和构建**

Run: `npm.cmd run test`

Expected: all frontend tests pass.

Run: `npm.cmd run build`

Expected: frontend production build succeeds.

- [ ] **Step 3: 执行迁移验证**

Run: `docker compose exec -T backend alembic upgrade head`

Expected: migration `026_add_work_calendars` completes without error and can be run again without changing data.

- [ ] **Step 4: 执行 Docker 冒烟验证**

Run: `docker compose up -d --build backend frontend`；随后访问管理员“时限与提醒”，验证工作日历、手工例外、导入预览、批量绑定和节点时限页均能打开。

- [ ] **Step 5: 检查差异并一次提交**

Run: `git diff --check`；确认只包含本任务代码、测试、迁移、文档和前端修改，不包含 `.superpowers/brainstorm/`、本地数据库或构建产物；恢复/保留用户已有的 `backend/tests/test_erp_kingdee_client.py` 删除改动，不将其混入本任务。

提交摘要：`新增工作日历与工作时间提醒配置`

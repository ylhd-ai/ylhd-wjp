# 阶段0基础设施与身份映射实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (- [ ]) syntax for tracking.

**Goal:** 在不改变现有询案前段流程、不调用真实 ERP 和企业微信的前提下，完成阶段0安全配置、基础表、管理员/业务角色、ERP身份映射接口与管理页，以及旧测试数据的受控清理能力。

**Architecture:** 保留 orders 与 users 作为主记录和登录入口；ERP身份、镜像、同步底座、PMC扩展状态和业务角色使用独立表。管理员权限由后端依赖校验，身份映射由事务服务写入并配套审计；企微在发送函数边界模拟隔离，ERP只配置不调用。

**Tech Stack:** FastAPI、SQLAlchemy 2 async、Alembic、SQLite/MySQL、Pydantic Settings、Vue 3、Pinia、Vue Router、Naive UI、Vitest。

## Global Constraints

- 以 docs/阶段0实施细节-基础设施与身份映射.md 和已确认设计文档为权威；不采用旧文档的 users.erp_user_tag、users.erp_user_name、“ERP账号连接”和真实 verify 接口。
- identity_mode 默认 mock，wecom_delivery_enabled 默认 false；不得向真实企业微信发消息。
- 阶段0不得创建、提交或审批 ERP 销售订单，不执行 ERP MRP、投放、采购、生产、委外或领料，不注册真实 ERP 定时同步。
- 不保存员工 ERP 密码、Cookie、Token、认证响应或完整请求头；ERP密码字段只能是 SecretStr，且只能由未来 ERP 客户端读取。
- user_erp_identities 使用独立表；有效 ERP 来源、组织和规范化工号只能绑定一个有效系统用户。
- 停用是逻辑停用，不物理删除；绑定、替换、停用、管理员级别变更必须写入 audit_logs。
- 不覆盖工作区已有用户变更；每个提交只包含本任务列出的文件。

---

### Task 1: 安全配置、启动保护与通知隔离

**Files:**
- Modify: backend/app/config.py
- Modify: backend/app/main.py
- Modify: backend/app/notifications/wecom.py
- Modify: backend/app/notifications/processor.py
- Modify: docker-compose.yml
- Create: backend/.env.example
- Test: backend/tests/test_phase0_security.py
- Test: backend/tests/test_phase0_compose_security.py

**Interfaces:**
- 产生 Settings.erp_enabled、ERP地址/账号/密码/超时/同步配置、Settings.identity_mode、Settings.wecom_delivery_enabled。
- 产生 validate_runtime_safety(settings: Settings) -> None。
- wecom.send_textcard 在 mock 或 delivery disabled 时返回 {"errcode": 0, "simulated": True}，不产生网络请求。

- [ ] **Step 1: 写失败测试**

~~~python
def test_mock_identity_cannot_enable_real_wecom_delivery():
    settings = Settings(
        debug=False, jwt_secret="real-jwt", onlyoffice_jwt_secret="real-onlyoffice",
        database_url="mysql+aiomysql://app:real-pass@mysql/damo",
        identity_mode="mock", wecom_delivery_enabled=True,
    )
    with pytest.raises(RuntimeError, match="模拟企微"):
        validate_runtime_safety(settings)


@pytest.mark.asyncio
async def test_mock_wecom_send_does_not_create_http_request(monkeypatch):
    settings = Settings(identity_mode="mock", wecom_delivery_enabled=False)
    monkeypatch.setattr("app.notifications.wecom.get_settings", lambda: settings)
    monkeypatch.setattr("httpx.AsyncClient", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("mock mode must not create an HTTP request")
    ))
    result = await send_textcard("mock_pmc_001", "测试", "内容", "http://app/orders/1")
    assert result == {"errcode": 0, "simulated": True}
~~~

另测 Compose 的必填密钥、回环绑定和 Adminer maintenance profile。

- [ ] **Step 2: 验证 RED**

~~~powershell
$env:PYTHONPATH='backend'; pytest backend/tests/test_phase0_security.py backend/tests/test_phase0_compose_security.py -q
~~~

预期：因配置、启动保护和 Compose 控制不存在而失败。

- [ ] **Step 3: 实现配置与启动校验**

在 Settings 中加入以下安全默认值，移除可用生产密钥：

~~~python
erp_enabled: bool = False
erp_auth_url: str = ""
erp_query_base_url: str = ""
erp_service_username: str = ""
erp_service_password: SecretStr | None = None
erp_connect_timeout_seconds: int = 15
erp_read_timeout_seconds: int = 30
erp_sales_sync_interval_seconds: int = 120
erp_sync_overlap_seconds: int = 300
identity_mode: str = "mock"
wecom_delivery_enabled: bool = False
~~~

实现 validate_runtime_safety：非调试环境拒绝空值/已知默认 JWT 和 OnlyOffice 密钥，拒绝连接串包含 damo123 或 root123，拒绝 mock 身份开启真实企微发送。在 FastAPI startup 中，后台任务启动前调用此函数。

- [ ] **Step 4: 实现通知 dry-run 与 Compose 隔离**

send_textcard 首行判断 delivery disabled 或 identity mock，直接返回模拟响应；只有生产分支才获取 token 或调用 httpx.AsyncClient。outbox 继续落库并记录模拟日志。

Compose 中将 DATABASE_URL、JWT_SECRET、ONLYOFFICE_JWT_SECRET、MySQL密码和Root密码改为必填环境变量，例如：

~~~yaml
environment:
  DATABASE_URL: \${DATABASE_URL:?DATABASE_URL is required}
  JWT_SECRET: \${JWT_SECRET:?JWT_SECRET is required}
  ONLYOFFICE_JWT_SECRET: \${ONLYOFFICE_JWT_SECRET:?ONLYOFFICE_JWT_SECRET is required}
~~~

MySQL、Redis、backend、Adminer端口绑定 127.0.0.1；Adminer 使用 profiles: ["maintenance"]。main.py 不注册 ERP 同步。

- [ ] **Step 5: 验证 GREEN**

运行 Step 2 命令，预期所有安全测试通过且 HTTP 客户端未被调用。

- [ ] **Step 6: 提交**

~~~powershell
git add backend/app/config.py backend/app/main.py backend/app/notifications/wecom.py backend/app/notifications/processor.py docker-compose.yml backend/.env.example backend/tests/test_phase0_security.py backend/tests/test_phase0_compose_security.py
git commit -m "feat: add phase 0 security configuration guards"
~~~

### Task 2: 身份、ERP基础模型与迁移012

**Files:**
- Modify: backend/app/auth/models.py
- Create: backend/app/erp/__init__.py
- Create: backend/app/erp/models.py
- Create: backend/app/audit/__init__.py
- Create: backend/app/audit/models.py
- Modify: backend/app/db/migrations/env.py
- Create: backend/app/db/migrations/versions/012_add_foundation_identity_and_erp_tables.py
- Test: backend/tests/test_phase0_schema.py
- Test: backend/tests/test_phase0_migration.py

**Interfaces:**
- 产生 UserBizRole、UserErpIdentity、ErpOrderMirror、ErpOrderLink、ErpStatusEvent、SyncJob、SyncCursor、SyncError、PmcOrderStatus、AuditLog。
- migration revision 为 012，down_revision 为 011。
- env.py 导入所有新模型。

- [ ] **Step 1: 写失败 schema 测试**

~~~python
def test_phase0_models_expose_all_foundation_tables():
    expected = {
        "user_biz_roles", "user_erp_identities", "erp_order_mirrors",
        "erp_order_links", "erp_status_events", "sync_jobs", "sync_cursors",
        "sync_errors", "pmc_order_statuses", "audit_logs",
    }
    assert expected <= set(Base.metadata.tables)


def test_erp_mirror_quantity_uses_numeric():
    column = ErpOrderMirror.__table__.c.qty
    assert isinstance(column.type, Numeric)
    assert column.type.precision == 18
    assert column.type.scale == 6
~~~

另测 revision=012、down_revision=011。

- [ ] **Step 2: 验证 RED**

~~~powershell
$env:PYTHONPATH='backend'; pytest backend/tests/test_phase0_schema.py backend/tests/test_phase0_migration.py -q
~~~

预期：因阶段0模型和迁移不存在而失败。

- [ ] **Step 3: 实现模型与约束**

User 增加 admin_level。身份模型至少使用以下列：

~~~python
class UserBizRole(Base):
    __tablename__ = "user_biz_roles"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    biz_role = Column(String(32), nullable=False)
    __table_args__ = (UniqueConstraint("user_id", "biz_role", name="uq_user_biz_role"),)


class UserErpIdentity(Base):
    __tablename__ = "user_erp_identities"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    erp_source = Column(String(32), nullable=False, default="kingdee")
    erp_org_code = Column(String(64), nullable=False, default="default")
    erp_user_tag = Column(String(128), nullable=False)
    erp_user_name = Column(String(128))
    status = Column(String(32), nullable=False, default="mapped_unverified")
    is_active = Column(Boolean, nullable=False, default=True)
    active_identity_key = Column(String(256), unique=True)
    verified_at = Column(DateTime)
    verified_by = Column(Integer, ForeignKey("users.id"))
    disabled_at = Column(DateTime)
    disabled_by = Column(Integer, ForeignKey("users.id"))
    disable_reason = Column(Text)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
~~~

ERP镜像/同步/状态模型必须有明确外键、索引、JSON payload、Numeric(18,6) 数量，不含可人工维护的双门禁布尔值。AuditLog 使用 JSON 前后值且不含密码类字段。

- [ ] **Step 4: 实现迁移012并注册模型**

upgrade 显式创建每一列：增加 users.admin_level，创建9张阶段0基础表和 audit_logs，建立外键/唯一键/索引/默认值，并把已有 admin 初始化为 super。downgrade 先删子表，再仅删除 admin_level。

- [ ] **Step 5: 验证迁移**

~~~powershell
$env:PYTHONPATH='backend'; pytest backend/tests/test_phase0_schema.py -q
$env:DATABASE_URL='sqlite+aiosqlite:///./phase0-empty.db'; alembic upgrade head
$env:DATABASE_URL='sqlite+aiosqlite:///./phase0-empty.db'; alembic downgrade 011
~~~

预期：升级到012、回退到011；只删除本次创建的临时数据库。

- [ ] **Step 6: 提交**

~~~powershell
git add backend/app/auth/models.py backend/app/erp backend/app/audit backend/app/db/migrations/env.py backend/app/db/migrations/versions/012_add_foundation_identity_and_erp_tables.py backend/tests/test_phase0_schema.py backend/tests/test_phase0_migration.py
git commit -m "feat: add phase 0 identity and ERP foundation tables"
~~~

### Task 3: 管理员、业务角色、身份服务与接口

**Files:**
- Modify: backend/app/auth/middleware.py
- Modify: backend/app/auth/routes.py
- Modify: backend/app/admin/schemas.py
- Modify: backend/app/admin/routes.py
- Create: backend/app/audit/service.py
- Create: backend/app/admin/identity_service.py
- Test: backend/tests/test_phase0_identity_service.py
- Test: backend/tests/test_phase0_identity_api.py

**Interfaces:**
- require_super_admin(current_user: User) -> User、require_developer_admin(current_user: User) -> User。
- normalize_identity_part(value: str) -> str、build_active_identity_key(source, org_code, user_tag) -> str。
- bind_identity(db, *, target_user_id, actor_id, erp_source, erp_org_code, erp_user_tag, erp_user_name) -> UserErpIdentity。
- disable_identity(db, *, identity_id, actor_id, reason) -> None。

- [ ] **Step 1: 写失败服务/API测试**

~~~python
async def test_duplicate_active_identity_is_rejected(session, users):
    await bind_identity(session, target_user_id=users[0].id, actor_id=users[2].id,
                        erp_source="kingdee", erp_org_code="default",
                        erp_user_tag="K001", erp_user_name="张三")
    with pytest.raises(ConflictError):
        await bind_identity(session, target_user_id=users[1].id, actor_id=users[2].id,
                            erp_source="kingdee", erp_org_code="default",
                            erp_user_tag=" k001 ", erp_user_name="李四")


async def test_disable_then_rebind_preserves_audit(session, users):
    identity = await bind_identity(
        session, target_user_id=users[0].id, actor_id=users[2].id,
        erp_source="kingdee", erp_org_code="default",
        erp_user_tag="K001", erp_user_name="张三",
    )
    await disable_identity(session, identity_id=identity.id, actor_id=users[2].id, reason="工号变更")
    replacement = await bind_identity(
        session, target_user_id=users[0].id, actor_id=users[2].id,
        erp_source="kingdee", erp_org_code="default",
        erp_user_tag="K001", erp_user_name="张三",
    )
    assert replacement.is_active is True
    assert identity.status == "disabled"
    assert await session.scalar(select(func.count(AuditLog.id))) == 2
~~~

API测试断言 viewer、normal admin 对四个身份接口均为403；super admin 可列表、绑定、停用、汇总；响应不含密码字段。

- [ ] **Step 2: 验证 RED**

~~~powershell
$env:PYTHONPATH='backend'; pytest backend/tests/test_phase0_identity_service.py backend/tests/test_phase0_identity_api.py -q
~~~

预期：因依赖、服务、模型和路由不存在而失败。

- [ ] **Step 3: 实现权限与审计**

~~~python
async def require_super_admin(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "admin" or current_user.admin_level != "super":
        raise HTTPException(status_code=403, detail="需要超级管理员权限")
    return current_user
~~~

审计服务需过滤包含 password、token、cookie、secret、authorization 的键，不序列化敏感值。

- [ ] **Step 4: 实现事务身份服务**

输入均 strip 后校验，身份键组件再 casefold；空来源/组织/工号/显示名拒绝。对目标用户和冲突身份使用行锁（数据库支持时），拒绝另一个有效映射使用相同键。同用户更新写前后审计；停用后重绑新建有效行。停用必须有非空原因，设置 disabled 状态、操作人/时间并清空 active_identity_key，不能 delete。

- [ ] **Step 5: 实现接口和业务角色维护**

新增精确接口：

| Method | Path | Permission |
|---|---|---|
| GET | /api/admin/erp-identities | super admin |
| PUT | /api/admin/erp-identities/{user_id} | super admin |
| DELETE | /api/admin/erp-identities/{identity_id} | super admin |
| GET | /api/admin/erp-identities/summary | super admin |

列表分页且 page size <=100，支持姓名、模拟 UserID、业务角色、状态过滤，不加载审计全集。增加 PUT /api/admin/users/{user_id}/biz-roles，校验固定角色并写审计。/api/auth/me 增加 admin_level、identity_mode，不返回密钥。

- [ ] **Step 6: 验证 GREEN**

~~~powershell
$env:PYTHONPATH='backend'; pytest backend/tests/test_phase0_identity_service.py backend/tests/test_phase0_identity_api.py -q
~~~

预期：权限、唯一性、停用/重绑、分页、审计和密码缺失测试全部通过。

- [ ] **Step 7: 提交**

~~~powershell
git add backend/app/auth/middleware.py backend/app/auth/routes.py backend/app/admin/schemas.py backend/app/admin/routes.py backend/app/audit/service.py backend/app/admin/identity_service.py backend/tests/test_phase0_identity_service.py backend/tests/test_phase0_identity_api.py
git commit -m "feat: add ERP identity mapping administration APIs"
~~~

### Task 4: 旧测试订单审计与受控清理

**Files:**
- Create: backend/scripts/audit_and_clean_demo_orders.py
- Test: backend/tests/test_phase0_cleanup.py
- Modify: README.md only if the final command differs from help text

**Interfaces:**
- collect_order_cleanup_snapshot(db, order_ids: list[int] | None) -> dict：只读。
- backup_order_files(snapshot, backup_root: Path) -> dict：仅复制清单内文件并返回 SHA-256。
- delete_confirmed_order_records(db, order_ids: list[int], confirmation: str) -> None：要求 confirmation == DELETE_PHASE0_TEST_ORDERS 且必须显式 IDs。

- [ ] **Step 1: 写失败测试**

~~~python
async def test_cleanup_snapshot_is_read_only(session):
    before = await count_orders(session)
    snapshot = await collect_order_cleanup_snapshot(session, [1])
    assert snapshot["order_ids"] == [1]
    assert await count_orders(session) == before


async def test_cleanup_rejects_missing_explicit_confirmation(session):
    with pytest.raises(ValueError, match="DELETE_PHASE0_TEST_ORDERS"):
        await delete_confirmed_order_records(session, [1], confirmation="yes")
~~~

- [ ] **Step 2: 验证 RED**

~~~powershell
$env:PYTHONPATH='backend'; pytest backend/tests/test_phase0_cleanup.py -q
~~~

预期：因安全清理模块不存在而失败。

- [ ] **Step 3: 实现只读优先清理**

CLI 默认 snapshot-only，删除必须显式指定 --order-id、先备份、输出前后计数和哈希；不得复用现有 broad --confirm-delete-orders，也不得从数据库计数差异推断磁盘删除范围。

- [ ] **Step 4: 测试并执行本地只读盘点**

~~~powershell
$env:PYTHONPATH='backend'; pytest backend/tests/test_phase0_cleanup.py -q
$env:PYTHONPATH='backend'; python backend/scripts/audit_and_clean_demo_orders.py --dry-run
~~~

预期：不修改 backend/damo.db 或附件目录。只有盘点确认精确旧测试订单 ID 后才能执行显式备份/删除；无法确认则停止。

- [ ] **Step 5: 提交**

~~~powershell
git add backend/scripts/audit_and_clean_demo_orders.py backend/tests/test_phase0_cleanup.py README.md
git commit -m "feat: add controlled phase 0 order cleanup workflow"
~~~

### Task 5: ERP身份映射管理页

**Files:**
- Create: frontend/src/api/erpIdentities.js
- Create: frontend/src/pages/ErpIdentityPage.vue
- Modify: frontend/src/router/index.js
- Modify: frontend/src/stores/user.js
- Modify: frontend/src/components/Layout.vue
- Create: frontend/src/__tests__/erp-identity-page.spec.js

**Interfaces:**
- API functions: getErpIdentities(params)、getErpIdentitySummary()、updateErpIdentity(userId, payload)、disableErpIdentity(identityId, reason)、updateUserBizRoles(userId, bizRoles)。
- Route: /erp-identities，meta { adminLevel: 'super' }。
- Menu label: ERP身份映射。

- [ ] **Step 1: 写失败路由/组件测试**

~~~javascript
it('shows ERP identity mapping only to super admins', () => {
  expect(canAccessRoute({ meta: { adminLevel: 'super' }},
    { role: 'admin', adminLevel: 'super' })).toBe(true)
  expect(canAccessRoute({ meta: { adminLevel: 'super' }},
    { role: 'admin', adminLevel: 'normal' })).toBe(false)
})

it('renders mock warning and no verify control', () => {
  const wrapper = mount(ErpIdentityPage, { global: { plugins: [naiveUiTestPlugin] } })
  expect(wrapper.text()).toContain('当前使用模拟企微身份，消息不会发送到企业微信')
  expect(wrapper.text()).not.toContain('连接测试')
  expect(wrapper.text()).not.toContain('ERP密码')
})
~~~

- [ ] **Step 2: 验证 RED**

~~~powershell
Set-Location frontend; npm test -- --run src/__tests__/erp-identity-page.spec.js
~~~

预期：因路由、API、页面和 admin-level 守卫不存在而失败。

- [ ] **Step 3: 实现 API、store 字段和路由守卫**

新增 /admin/erp-identities Axios 封装；后端用户对象保留 snake_case 的 admin_level、identity_mode，Pinia store 暴露 computed 的 adminLevel = user.value?.admin_level 和 identityMode = user.value?.identity_mode；canAccessRoute 增加：

~~~javascript
if (to.meta?.adminLevel && store.adminLevel !== to.meta.adminLevel) return false
~~~

保留现有 role 守卫。

- [ ] **Step 4: 实现页面和菜单**

使用 Naive UI 分页表格，展示全部要求列和筛选、汇总计数、固定黄色模拟提示、只含来源/组织/工号/显示名的绑定/替换弹窗，以及必须填写原因的停用确认。不得添加 verify 按钮或密码输入。菜单仅对 role=admin 且 adminLevel=super 显示。

- [ ] **Step 5: 验证页面与构建**

~~~powershell
Set-Location frontend; npm test -- --run src/__tests__/erp-identity-page.spec.js; npm run build
~~~

预期：专项测试通过，Vite build 返回0。

- [ ] **Step 6: 提交**

~~~powershell
git add frontend/src/api/erpIdentities.js frontend/src/pages/ErpIdentityPage.vue frontend/src/router/index.js frontend/src/stores/user.js frontend/src/components/Layout.vue frontend/src/__tests__/erp-identity-page.spec.js
git commit -m "feat: add ERP identity mapping management page"
~~~

### Task 6: 阶段级验证与交付

**Files:**
- 只在验证发现真实缺陷时修改测试/文档，不修改无关用户变更。
- Verify: docs/阶段0实施细节-基础设施与身份映射.md
- Verify: docs/superpowers/specs/2026-08-26-phase0-foundation-identity-design.md

- [ ] **Step 1: 后端全量测试**

~~~powershell
$env:PYTHONPATH='backend'; pytest backend/tests -q
~~~

预期：既有询案、审批、看板、附件、OnlyOffice 测试和阶段0测试全部通过。

- [ ] **Step 2: 新库与保留数据副本迁移演练**

在新 SQLite 副本和包含既有 users/orders 的副本分别运行 alembic upgrade head、alembic downgrade 011，确认 revision 和表清单；不得在生产库执行 downgrade。

- [ ] **Step 3: 前端全量测试与构建**

~~~powershell
Set-Location frontend; npm test; npm run build
~~~

预期：0 failed，构建返回0。

- [ ] **Step 4: 对照阶段0清单**

逐项核对：无真实 ERP 调用、无真实企微发送、无员工 ERP 密码、仅超级管理员映射、无重复有效身份、停用/重绑审计、分页、模拟提示、回环端口、Adminer默认关闭、迁移证据和询案回归。

- [ ] **Step 5: 检查最终 diff 并报告证据**

~~~powershell
git status --short
git diff --check
~~~

报告精确测试数量、迁移 revision、清理盘点/备份状态和剩余阻塞；只有新鲜命令输出确认所有要求后才能声明完成。

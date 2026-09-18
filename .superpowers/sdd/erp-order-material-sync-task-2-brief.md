## Task 2: 创建 ERP 绑定、快照与同步运行记录的数据模型

**Files:**
- Create: `backend/app/erp/models.py`
- Create: `backend/app/db/migrations/versions/014_add_erp_order_material_sync.py`
- Create: `backend/tests/test_erp_models.py`

**Interfaces:**
- Produces `ErpOrderBinding`、`ErpOrderSnapshot`、`ErpPlanOrderSnapshot`、`ErpSupplyDocumentSnapshot`、`ErpSyncRun`。
- `ErpOrderBinding` 对每个 `orders.id` 至多一条有效绑定，包含 `sales_order_fid`、`sales_order_entry_id`、`next_sync_at`、`sync_lock_until`。
- `ErpSupplyDocumentSnapshot` 用 `external_document_id + external_entry_id` 作来源键；采购订单以采购申请快照 ID 作父级，构成前端两层展示。

- [ ] **Step 1: 写出模型约束测试。**

```python
async def test_one_order_cannot_bind_two_sales_order_entries(self):
    db.add(ErpOrderBinding(order_id=order.id, sales_order_fid="1", sales_order_entry_id="11"))
    await db.flush()
    db.add(ErpOrderBinding(order_id=order.id, sales_order_fid="2", sales_order_entry_id="22"))
    with self.assertRaises(IntegrityError):
        await db.flush()

async def test_purchase_order_snapshot_references_its_requisition_parent(self):
    requisition = ErpSupplyDocumentSnapshot(document_kind="purchase_requisition", ...)
    purchase = ErpSupplyDocumentSnapshot(document_kind="purchase_order", parent_id=requisition.id, ...)
    self.assertEqual(requisition.id, purchase.parent_id)
```

- [ ] **Step 2: 运行失败测试。**

Run: `cd backend; python -m unittest tests.test_erp_models -v`
Expected: FAIL，因为 ERP ORM 模型和表尚未定义。

- [ ] **Step 3: 编写模型与 migration。**

```python
class ErpOrderBinding(Base):
    __tablename__ = "erp_order_bindings"
    order_id = Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, unique=True)
    sales_order_fid = Column(String(64), nullable=False)
    sales_order_entry_id = Column(String(64), nullable=False)
    bound_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    next_sync_at = Column(DateTime, nullable=True, index=True)
    sync_lock_until = Column(DateTime, nullable=True, index=True)
```

在 migration 中创建五张表、来源键唯一索引、订单外键、父子采购单据外键与 `upgrade()/downgrade()`。使用 `Numeric` 保存数量，使用 UTC `DateTime` 保存同步/锁定时间；状态同时保存原始编码和本地展示名称。迁移不得写入或重置现有订单数据。

- [ ] **Step 4: 运行模型测试和 migration 验证。**

Run: `cd backend; python -m unittest tests.test_erp_models -v; alembic upgrade head; alembic downgrade -1; alembic upgrade head`
Expected: 模型测试 PASS，迁移能升级、降级再升级；测试环境与本地开发库均不产生重复表。

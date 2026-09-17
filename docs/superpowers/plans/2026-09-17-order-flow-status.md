# 订单连续流转与状态展示实施计划

> **For implementation:** 必须遵循 `executing-plans`，逐项执行、先测后改，并在每个任务完成后运行其验证命令。

**目标：** 把当前“审批中心”改为订单连续流转系统；以立项号为主标识，保留询案期共享文件/OnlyOffice 编辑，并在首期用本地占位状态模拟 ERP 节点，不访问真实 ERP。

**技术路线：** 扩展现有阶段定义和订单状态，复用 `OrderStageAssignee` 作为业务处理人配置，增加处理规则、跳转范围和生命周期状态；保持原附件/归档逻辑不变。后端接口继续使用 `/complete-stage`、`/reject-stage`，前端切换为“完成并流转”“驳回”。

---

## 任务 1：建立阶段与流程配置基础

**文件：**
- 修改：`backend/app/workflow/inquiry_stages.py`
- 修改：`backend/app/workflow/level_models.py`
- 新增：`backend/app/db/migrations/versions/013_add_order_flow_configuration.py`
- 修改：`backend/app/admin/routes.py`
- 修改：`backend/app/orders/schemas.py`
- 测试：`backend/tests/test_order_flow_configuration.py`

**步骤：**
1. 先写失败测试，覆盖六个阶段、完整节点顺序、ERP 占位节点、处理规则与跳转配置的校验。
2. 定义统一阶段元数据：阶段码、阶段名称、归属大阶段、下一节点、资料可用标志、默认状态来源（manual/erp-placeholder）。
3. 为处理人配置增加完成规则（任一人/全部人）及管理员可设置的跳转范围；迁移保留现有数据并提供安全默认值。
4. 扩展管理端读写接口，移除新流程对多级审批配置的依赖。
5. 运行：`pytest backend/tests/test_order_flow_configuration.py -q`。

## 任务 2：先测后改订单流转与生命周期

**文件：**
- 修改：`backend/app/orders/models.py`
- 修改：`backend/app/orders/service.py`
- 修改：`backend/app/orders/routes.py`
- 修改：`backend/app/orders/schemas.py`
- 测试：`backend/tests/test_order_flow_lifecycle.py`
- 测试：`backend/tests/test_inquiry_workflow.py`

**步骤：**
1. 先写失败测试，覆盖：新订单从询案发起开始、处理人完成流转、必填驳回理由、资料阶段范围、ERP 占位节点可本地推进、无需运算跳转、暂停/恢复、终止/管理员恢复。
2. 更新创建、流转、驳回和任务查询服务，完全以阶段处理人和完成规则驱动；不再要求审批层级。
3. 添加订单生命周期接口与审计历史；限制发起人/管理员权限，并阻止暂停/终止订单继续正常流转。
4. 保持文件上传、下载、在线编辑及 `ERP_ORDER` 时的资料归档逻辑，且仅在下 ERP 前暴露资料操作。
5. 运行：`pytest backend/tests/test_order_flow_lifecycle.py backend/tests/test_inquiry_workflow.py backend/tests/test_inquiry_files.py -q`。

## 任务 3：改造页面为流转中心

**文件：**
- 修改：`frontend/src/components/ContinuousFlow.vue`
- 修改：`frontend/src/pages/OrderDetailPage.vue`
- 修改：`frontend/src/pages/OrderListPage.vue`
- 修改：`frontend/src/pages/WorkflowConfigPage.vue`
- 修改：`frontend/src/components/Layout.vue`
- 修改：`frontend/src/api/orders.js`
- 测试：`frontend/src/components/__tests__/ContinuousFlow.spec.js`
- 测试：`frontend/src/pages/__tests__/OrderDetailPage.spec.js`（如目录不存在则新增）

**步骤：**
1. 先让组件测试失败，覆盖六阶段节点展示、立项号主显示、资料区显隐和驳回理由校验。
2. 替换旧审批阶段条为完整连续流程，显示本地 ERP 占位/分支占位信息。
3. 订单详情在下 ERP 前仅展示一个“资料汇总”和现有附件操作；下 ERP 后隐藏资料区，仅保留“完成并流转”“驳回”和生命周期操作。
4. 列表移除 ERP 订单号，改为立项号主列、询案号辅助列，并反映阶段/节点/处理人/状态。
5. 流程配置保留处理人、完成规则、允许跳转范围及本地刷新间隔设置，移除新流程入口中的审批层级概念。
6. 运行：`npm test -- --run`（在 `frontend` 目录）。

## 任务 4：迁移、回归与构建

**文件：**
- 修改：`README.md`（仅更新实际变更的运行说明）
- 修改：`工业流程多Agent系统-后端说明文档.md`（仅更新实际变更的接口说明）

**步骤：**
1. 用 Alembic 在干净数据库升级并确认升级链可执行；检查升级后旧订单有可显示的兼容状态。
2. 执行全部后端测试、全部前端测试与前端生产构建。
3. 核查接口与页面：没有真实 ERP 请求、没有 ERP 订单号显示、OnlyOffice/附件行为仍可用。
4. 汇报测试命令、结果和后续真实 ERP 接入时所需字段。

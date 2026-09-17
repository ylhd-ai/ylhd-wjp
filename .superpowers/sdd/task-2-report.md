# Task 2 实施报告：订单管理页面

## 状态

已完成订单管理页面的截图式布局改造，未修改后端模型、接口或流程配置页面。

## 修改范围

- `frontend/src/pages/OrderListPage.vue`
  - 页面改为浅灰画布、标题区、绿色“新建询案”按钮、筛选栏和白色圆角订单卡片。
  - 保留 `filter_type`、`node`、`search`、`page`、`page_size` 的路由查询、列表请求、分页和详情返回路径。
  - 显示询案号、立项号、客户、当前阶段、当前节点、分支进度、当前处理人、生命周期状态及更新时间。
  - 不支持的“全部节点”“全部处理人”“ERP 状态”以禁用的可视控件展示，不会向 API 发送不支持的参数。
- `frontend/src/utils/constants.js`
  - 新增统一的阶段与节点显示名称，供订单列表显示完整中文流程节点。

## TDD 记录

实现前执行：

```text
cd E:\damo\frontend
npm.cmd test -- --run src/__tests__/management-pages.spec.js src/__tests__/orders.spec.js
```

结果：失败，订单列表缺少 `order-list-card`；流程配置页缺少 `pmc-config-card`。这是 Task 1 新增结构测试的预期 RED 状态。

实现后再次执行同一命令：订单列表断言与 `orders.spec.js` 全部通过；剩余 1 个失败仅为尚未实施的 Task 3 流程配置断言。

## 验证

- 聚焦测试：5/6 通过；失败项为流程配置 Task 3 的 `pmc-config-card`，与本任务改动无关。
- 完整前端测试：37/38 通过；同一流程配置断言为唯一失败。
- `npm.cmd run build`：通过，Vite 生产构建成功。
- `git diff --check -- frontend/src/pages/OrderListPage.vue frontend/src/utils/constants.js`：通过。

## 关注项

当前订单列表接口尚未提供真实的处理人、采购/委外/自制分支完成度和 ERP 状态字段。页面对此使用“待配置”“ERP 待同步”占位显示，且禁用相应筛选控件；后续接入 ERP 与处理人数据时可直接替换这些展示值，无需改变当前查询参数。

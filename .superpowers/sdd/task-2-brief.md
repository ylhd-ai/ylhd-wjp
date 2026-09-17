# Task 2: 重做订单管理页面

Modify only frontend/src/pages/OrderListPage.vue and, if required for visible labels, frontend/src/utils/constants.js.

Implement the confirmed screenshot-style order management layout:
- pale gray page canvas and white rounded order-list-card
- heading “订单列表”, subtitle, and green “新建询案” button
- filter-bar with visible controls for 全部阶段、全部节点、全部处理人、生命周期、ERP 状态; existing functional query-backed controls must preserve filter_type/node/search/page/page_size behavior, while unsupported handler/ERP visual controls must not send unsupported API params
- table rows prominently show both inquiry number and project number, customer, current phase, current node, branch progress, current handler, lifecycle status, and update time
- keep existing active filter close behavior, pagination, loading behavior, detail navigation, and new inquiry navigation

Use the existing listOrders, nodeLabels, filterTypeMap, orderDetailLocation, and orderListReturnPath APIs/helpers. Keep changes focused on the page; do not touch backend models. Add the class markers required by the failing test: filter-bar, order-list-card, lifecycle, and a clear inquiry/project metadata cell. Run the focused management-pages and orders tests, then the full frontend suite and production build. Commit the production page changes and write the full report to E:\damo\.superpowers\sdd\task-2-report.md. Return only status, commit, test summary, report path, and concerns.

# Task 2 diff package

Base: 01d5909
Head: d7c00b9

Changed files:
- frontend/src/pages/OrderListPage.vue: replaced the old compact layout with a screenshot-style heading, filter bar, disabled visual placeholders for unsupported handler/node/ERP filters, card table, and expanded columns for inquiry/project, phase, node, branch progress, handler, lifecycle, and update time. Existing route parsing, listOrders request, pagination, and detail navigation were retained.
- frontend/src/utils/constants.js: added/normalized phaseLabels and stageLabels plus paused/today_completed filter labels used by the page.

The implementer report is at E:\damo\.superpowers\sdd\task-2-report.md. Focused order tests passed; the only remaining full-suite failure was the expected Task 3 workflow-config marker.

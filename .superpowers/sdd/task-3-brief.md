# Task 3: 重做流程配置页面布局

Modify frontend/src/pages/WorkflowConfigPage.vue only unless a minimal outer-style change is required in frontend/src/components/NodeTransitionsEditor.vue.

Keep every existing configuration capability and handler: getTransitions/addTransition/deleteTransition, node tree/version APIs, stage assignee APIs, showHistory, doRevertNode, showEditNode, confirmEditNode, saveStageAssignees, and saveTransitions.

Add the confirmed screenshot-style organization:
- a top two-column layout
- left pmc-config-card showing the PMC stages “审批下推计划订单完成”, “物料齐套确认”, and “PMC 生产计划已下发”, current assignees, completion rule, and edit/save controls
- an orange warning callout explaining the “此订单无需运算” special jump
- right erp-sync-card showing enabled state, sync-normal status, last/next execution, sync interval, execution time window, and an “立即同步” button; this is a visual placeholder and must not call a real ERP endpoint
- below/right sync-results-card with three static placeholder results and a “查看日志” link
- existing stage assignee list, transition matrix, node version cards, node editor modal, approver modal, and history/revert modal remain available in lower card sections

Use class markers pmc-config-card, erp-sync-card, and sync-results-card. Use existing Naive UI components and scoped CSS, with two columns on desktop and one column below 900px. Do not change backend APIs or data models. Follow TDD: run the focused structural test before implementation and record RED, then run focused tests and npm.cmd run build before committing. Write the full report to E:\damo\.superpowers\sdd\task-3-report.md and return status, commit, tests, report path, and concerns.

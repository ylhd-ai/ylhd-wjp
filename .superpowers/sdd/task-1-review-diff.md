# Task 1 diff package

Base: 1810820
Head: 01d5909

The task adds frontend/src/__tests__/management-pages.spec.js. It reads OrderListPage.vue and WorkflowConfigPage.vue and asserts:

- order list contains filter-bar, order-list-card, 询案号, 立项号, lifecycle, and router.push
- workflow config contains pmc-config-card, erp-sync-card, sync-results-card, showHistory, doRevertNode, and confirmEditNode

The implementer reported a RED run with two failing tests because the production pages do not yet contain the new markers. No production Vue files were changed.

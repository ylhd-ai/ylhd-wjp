# Task 1: 为两个页面补充结构回归测试

Modify frontend/src/__tests__/frontend-fixes.spec.js only if needed and create frontend/src/__tests__/management-pages.spec.js.

Write tests first and run them so they fail for the missing screenshot-aligned layout markers. Assert that OrderListPage.vue contains filter-bar, order-list-card, inquiry/project columns, lifecycle filter, and detail navigation. Assert that WorkflowConfigPage.vue contains pmc-config-card, erp-sync-card, sync-results-card, and existing showHistory, doRevertNode, and confirmEditNode handlers.

Use Vitest and filesystem source assertions following the existing frontend test style. Do not modify production page files in this task. Run:

    cd E:\damo\frontend
    npm.cmd test -- --run src/__tests__/management-pages.spec.js

Record the expected RED result before implementation in the report. Commit only the test changes. Write the full report to E:\damo\.superpowers\sdd\task-1-report.md.

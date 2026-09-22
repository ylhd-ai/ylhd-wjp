# 询案资料文件夹浏览 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 将已上传的文件夹按目录展示，并支持双击进入、面包屑导航和返回上级，同时保持现有文件操作和 ZIP 下载能力。

**Architecture:** 后端继续返回现有 `relative_path`，不增加数据库字段或新接口；前端在 `OrderDetailPage.vue` 中将附件列表转换为当前目录的文件夹/文件条目，使用当前目录状态控制浏览范围。目录只是展示层模型，上传、下载、在线编辑、删除仍针对原始文件 ID。

**Tech Stack:** Vue 3 Composition API、Naive UI、Vitest、现有 FastAPI 文件接口。

## Global Constraints

- 保留 `relative_path` 作为文件夹层级来源，不改变已有数据库结构和上传接口。
- 文件夹仅支持浏览，不提供文件夹删除操作；文件删除仍走现有权限校验。
- 双击文件夹进入目录；文件仍保留下载、在线编辑和删除操作。
- 每个用户任务只创建一次中文摘要提交，不提交其他已有修改或未跟踪文件。

---

### Task 1: 添加目录浏览纯函数与失败测试

**Files:**
- Create: `frontend/src/utils/inquiry-file-browser.js`
- Test: `frontend/src/__tests__/inquiry-file-browser.spec.js`

**Interfaces:**
- Consumes: 后端文件对象，至少包含 `id`、`original_name`、`relative_path`。
- Produces: `buildDirectoryEntries(files, currentPath)`，返回 `{ folders, files }`；文件夹项包含 `type: 'folder'`、`name`、`path`，文件项包含 `type: 'file'` 和原文件对象。

- [x] **Step 1: Write the failing test**

```js
import { describe, expect, it } from 'vitest'
import { buildDirectoryEntries } from '../utils/inquiry-file-browser'

describe('询案资料目录浏览', () => {
  it('按相对路径只展示当前目录的文件夹和文件', () => {
    const files = [
      { id: 1, original_name: '生产单.xlsx', relative_path: '生产资料/生产单.xlsx' },
      { id: 2, original_name: '外观图.pdf', relative_path: '生产资料/图纸/外观图.pdf' },
      { id: 3, original_name: '说明书.pdf', relative_path: '说明书.pdf' },
    ]

    expect(buildDirectoryEntries(files, '')).toEqual({
      folders: [{ type: 'folder', name: '生产资料', path: '生产资料' }],
      files: [{ type: 'file', file: files[2] }],
    })
    expect(buildDirectoryEntries(files, '生产资料')).toEqual({
      folders: [{ type: 'folder', name: '图纸', path: '生产资料/图纸' }],
      files: [{ type: 'file', file: files[0] }],
    })
  })
})
```

- [x] **Step 2: Run test to verify it fails**

Run: `npm.cmd run test -- --run src/__tests__/inquiry-file-browser.spec.js`

Expected: FAIL because `frontend/src/utils/inquiry-file-browser.js` does not exist.

- [x] **Step 3: Write the minimal implementation**

实现 `buildDirectoryEntries(files, currentPath)`：规范化当前路径；对每个 `relative_path` 取相对当前目录的剩余路径；第一段作为唯一文件夹项，其余无分隔符的路径作为当前目录文件；按名称排序，文件夹优先。

- [x] **Step 4: Run test to verify it passes**

Run: `npm.cmd run test -- --run src/__tests__/inquiry-file-browser.spec.js`

Expected: 1 test file and 1 test pass.

### Task 2: 接入订单详情页目录浏览

**Files:**
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/__tests__/inquiry-editor.spec.js`

**Interfaces:**
- Consumes: `buildDirectoryEntries(files, currentPath)`、现有 `listInquiryFiles` 返回的 `relative_path`。
- Produces: 资料区的当前目录浏览、进入文件夹、返回上级和面包屑交互。

- [x] **Step 1: Write the failing test**

在 `inquiry-editor.spec.js` 增加源码断言，确认页面引用目录构建函数、维护当前目录、渲染文件夹双击入口、渲染面包屑和返回上级入口：

```js
it('按文件夹浏览资料并支持返回上级', () => {
  expect(orderDetailSource).toContain("import { buildDirectoryEntries } from '../utils/inquiry-file-browser'")
  expect(orderDetailSource).toContain('currentFilePath')
  expect(orderDetailSource).toContain('openFileFolder')
  expect(orderDetailSource).toContain('返回上级')
  expect(orderDetailSource).toContain('file-breadcrumb')
  expect(orderDetailSource).toContain('dblclick="openFileFolder(folder)"')
})
```

- [x] **Step 2: Run test to verify it fails**

Run: `npm.cmd run test -- --run src/__tests__/inquiry-editor.spec.js`

Expected: FAIL because the page has no directory state, helper, breadcrumb, or folder row.

- [x] **Step 3: Write the minimal implementation**

在页面中：

1. 引入 `buildDirectoryEntries`，增加 `currentFilePath = ref('')`。
2. 增加 `fileEntries = computed(() => buildDirectoryEntries(files.value, currentFilePath.value))`、`fileBreadcrumbs`、`openFileFolder(folder)` 和 `goToFilePath(path)`；资料重新加载后若当前目录已不存在则回到根目录。
3. 将资料列表改为先显示当前目录文件夹，再显示当前目录文件；文件夹行使用 `@dblclick` 进入，文件行保留现有下载、在线编辑和删除按钮。
4. 顶部显示“全部资料”及当前目录面包屑，当前目录非根目录时显示“返回上级”。
5. 文件夹图标和文件图标只做展示，不改变后端接口、文件 ID 或权限判断。

- [x] **Step 4: Run test to verify it passes**

Run: `npm.cmd run test -- --run src/__tests__/inquiry-editor.spec.js`

Expected: inquiry editor tests pass, including the new directory browsing assertion.

### Task 3: 完成回归验证并部署

**Files:**
- No additional source files.

- [x] **Step 1: Run frontend tests**

Run: `npm.cmd run test` from `E:\damo\frontend`.

Expected: all Vitest files pass with zero failures.

- [x] **Step 2: Build frontend**

Run: `npm.cmd run build` from `E:\damo\frontend`.

Expected: Vite exits with code 0.

- [x] **Step 3: Check the diff**

Run: `git diff --check` from `E:\damo`.

Expected: no whitespace errors; existing unrelated changes remain unstaged.

- [x] **Step 4: Rebuild the frontend container and check availability**

Run: `docker compose -f docker-compose.yml up -d --build frontend`

Then run: `docker compose -f docker-compose.yml ps frontend backend` and request `http://localhost/`.

Expected: both containers are Up and the HTTP response is 200.

- [x] **Step 5: Commit only this task**

Stage only the design/spec, plan, browser utility, page, and related test files; do not stage existing user changes. Create one Chinese-summary commit:

```text
支持询案资料文件夹浏览
```

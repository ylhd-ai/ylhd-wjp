# 询案资料文件夹上传与一键下载 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 在询案资料协同区支持保留目录结构的文件夹上传，并提供将当前询案全部资料打包为 ZIP 下载的按钮。

**Architecture:** 复用 `InquiryFile.current_path` 保存安全相对路径，`original_name` 保留文件名本身。后端统一校验路径、写入文件和生成临时 ZIP；前端增加文件夹选择器、资料路径展示和 Blob 下载入口。

**Tech Stack:** FastAPI、异步 SQLAlchemy、Python `zipfile`/临时文件、Vue 3 Composition API、Axios、Vitest、Docker Compose。

## Global Constraints

- 一个用户任务作为一个完整交付单元，代码、测试、设计文档和部署验证最后一次中文摘要提交。
- 后端权限必须在接口中校验；前端按钮隐藏不等于授权。
- 文件路径只能是询案暂存目录内的安全相对路径，禁止路径穿越。
- 继续遵守当前允许扩展名、单文件 20MB 和询案文件数量上限。
- 旧的单文件附件、在线编辑和归档数据必须兼容。

---

### Task 1: 后端相对路径存储与安全校验

**Files:**
- Modify: `backend/app/orders/files.py`
- Test: `backend/tests/test_inquiry_files.py`

**Interfaces:**
- `files._attachment_relative_path(filename: str) -> str` 返回规范化相对路径。
- `files.resolve_attachment_path(order, attachment) -> Path` 支持嵌套目录并确保结果位于询案目录内。
- `files.store_uploaded_file(...)` 以相对路径判定重名并保存文件名与路径。

- [x] **Step 1: Write failing tests**

在 `InquiryFileTests` 中增加：相对路径 `项目A/报价.xlsx` 可保存且 `current_path` 保留目录；同一目录重名被拒绝、不同目录同名可保存；`../outside.xlsx` 和绝对路径被拒绝。

- [x] **Step 2: Run focused backend tests**

运行 `pytest backend/tests/test_inquiry_files.py -q`，新增路径测试应先失败，现有单文件测试应继续通过。

- [x] **Step 3: Implement minimal path support**

用 POSIX 规则统一 `/` 和 `\\`，拒绝绝对路径及 `.`、`..` 段；用 `current_path` 做重复判断；`original_name` 保存 basename；修改在线编辑保存路径参数，使嵌套文件编辑仍写回原目录。

- [x] **Step 4: Run focused backend tests again**

运行 `pytest backend/tests/test_inquiry_files.py -q`，预期全部通过。

---

### Task 2: 后端文件夹上传与批量 ZIP 下载接口

**Files:**
- Modify: `backend/app/orders/routes.py`
- Modify: `backend/app/orders/files.py`
- Test: `backend/tests/test_inquiry_files.py`

**Interfaces:**
- `GET /api/orders/{order_id}/files/download-all` 返回 `application/zip`。
- 新增文件服务函数，接收订单和附件列表，生成临时 ZIP 路径并保证 ZIP 条目使用安全相对路径。
- 批量上传继续使用现有 `POST /api/orders/{order_id}/files`，通过 `UploadFile.filename` 接收相对路径。

- [x] **Step 1: Write failing tests**

增加 ZIP 测试：两个目录下的文件生成 ZIP 后保留 `A/a.txt`、`B/b.txt`；没有可用资料时得到明确错误；接口使用订单访问权限；ZIP 不包含绝对路径或 `..`。

- [x] **Step 2: Run focused backend tests**

运行 `pytest backend/tests/test_inquiry_files.py -q`，新增 ZIP 测试应失败。

- [x] **Step 3: Implement download service and route**

使用 `zipfile.ZipFile` 写入临时文件，条目名取附件相对路径；路由放在文件 ID 下载路由之前，复用 `_get_order_detail_access`，用 `FileResponse` 返回并在响应结束后清理临时文件。上传接口保留现有事务回滚行为。

- [x] **Step 4: Run focused backend tests**

运行 `pytest backend/tests/test_inquiry_files.py -q`，预期全部通过。

---

### Task 3: 前端文件夹入口、路径展示与全部下载

**Files:**
- Modify: `frontend/src/api/orders.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Test: `frontend/src/__tests__/inquiry-editor.spec.js`

**Interfaces:**
- `downloadAllInquiryFiles(id)` 调用 `/orders/{id}/files/download-all`，响应类型为 Blob。
- `uploadFiles` 继续接收单文件和文件夹选择器的 FileList，并提交 `webkitRelativePath`。

- [x] **Step 1: Write failing frontend tests**

增加源代码契约断言：页面存在“上传文件夹”“下载全部资料”、`webkitdirectory`、`webkitRelativePath` 和 `downloadAllInquiryFiles`；API 文件声明批量下载函数。

- [x] **Step 2: Run focused frontend tests**

运行 `npm.cmd run test -- --run src/__tests__/inquiry-editor.spec.js`，新增断言应先失败。

- [x] **Step 3: Implement the UI and API call**

在资料标题栏增加两个入口；文件夹输入使用 `type="file" multiple webkitdirectory`；上传时以相对路径作为 multipart filename；列表显示 `relative_path || original_name`；批量下载创建 Blob URL，下载名为 `询案_<询案号>_资料.zip`，并处理 loading/error 状态。

- [x] **Step 4: Run focused frontend tests and build**

运行 `npm.cmd run test -- --run src/__tests__/inquiry-editor.spec.js` 和 `npm.cmd run build`，预期通过。

---

### Task 4: 集成验证与交付

**Files:**
- Modify: `docs/superpowers/specs/2026-09-22-inquiry-folder-upload-design.md`
- Modify: `docs/superpowers/plans/2026-09-22-inquiry-folder-upload-plan.md`

- [x] **Step 1: Run backend file tests**

运行 `pytest backend/tests/test_inquiry_files.py -q`。

- [x] **Step 2: Run frontend test suite**

运行 `npm.cmd run test`；如发现本任务之外的用户并行修改导致既有失败，记录失败文件和原因，不修改无关文件。

- [x] **Step 3: Build and deploy containers**

运行 `npm.cmd run build`，然后运行 `docker compose -f docker-compose.yml up -d --build frontend backend`，核对两个容器为 Up 且 `Invoke-WebRequest -UseBasicParsing http://localhost/` 返回 HTTP 200。

- [x] **Step 4: Check diff and commit once**

运行 `git diff --check`，只暂存本任务文件，使用中文摘要一次提交：`支持询案资料文件夹上传与打包下载`。默认不推送远端。
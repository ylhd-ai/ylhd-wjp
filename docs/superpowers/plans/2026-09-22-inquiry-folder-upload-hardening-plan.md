# 询案资料文件夹上传增强实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 让包含子文件夹的资料上传稳定可控；遇到 Excel 临时锁定文件时提醒并阻止整批上传；将询案附件上限提高到 100 个，并通过分批上传避免单次请求超限。

**Architecture:** 前端先读取并校验整个 FileList，发现 `~$` 开头的 Excel 临时文件时直接提示用户关闭工作簿，不发送任何文件；其余文件按数量和总大小切分批次，通过现有上传接口提交。后端保留相对路径安全校验，并增加临时文件防线和 100 个附件上限；每批失败时沿用现有事务回滚行为。

**Tech Stack:** Vue 3、Axios、Vitest、FastAPI、异步 SQLAlchemy、pytest、Docker Compose。

## Global Constraints

- 不删除或静默跳过 Excel 临时文件；发现临时文件时整批阻止并提示用户。
- 正常 `.xls`、`.xlsx`、`.pdf`、`.docx`、`.png`、`.jpg`、`.jpeg`、`.zip` 文件继续允许上传。
- 单文件上限保持 20 MB；每个询案附件上限调整为 100 个。
- 每批最多 10 个文件且不超过 15 MB，Nginx 20 MB 请求体限制保持不变。
- 保留子文件夹相对路径、重复路径校验、权限校验和批次失败回滚。
- 只暂存本任务文件；不覆盖用户已有未提交修改。

---

### Task 1: 后端临时文件校验与附件数量配置

**Files:**
- Modify: `backend/app/config.py`
- Modify: `backend/app/orders/files.py`
- Test: `backend/tests/test_inquiry_files.py`

**Interfaces:**
- `Settings.inquiry_max_files` 的默认值为 `100`。
- `store_uploaded_file(...)` 对 `~$*.xls`、`~$*.xlsx` 抛出可直接展示给用户的 `ValueError`，并继续支持嵌套相对路径。

- [ ] **Step 1: Write failing tests**

在 `InquiryFilesTest` 中增加：临时 Excel 文件被拒绝且错误信息包含“请先关闭”；配置默认附件上限为 100；不同子目录的同名文件仍可保存。

- [ ] **Step 2: Run the focused tests and verify the expected failure**

运行 `pytest backend/tests/test_inquiry_files.py -q`，新增临时文件和默认配置断言应失败，失败原因应是行为尚未实现。

- [ ] **Step 3: Implement the minimal backend behavior**

将 `inquiry_max_files` 默认值改为 `100`；在相对路径规范化后，以 basename 判断 `~$` 前缀和 `.xls/.xlsx` 后缀，抛出包含文件名和“请先关闭对应工作簿后再上传”的异常；数量错误改为使用配置值生成提示。

- [ ] **Step 4: Run the focused tests and verify they pass**

运行 `pytest backend/tests/test_inquiry_files.py -q`，新增和现有测试全部通过。

### Task 2: 前端上传校验与分批提交

**Files:**
- Create: `frontend/src/utils/inquiry-upload.js`
- Modify: `frontend/src/pages/OrderDetailPage.vue`
- Modify: `frontend/src/api/orders.js`
- Test: `frontend/src/__tests__/inquiry-editor.spec.js`
- Test: `frontend/src/__tests__/inquiry-upload.spec.js`

**Interfaces:**
- `inspectInquiryUploadFiles(files, existingCount)` 返回 `{ files, temporaryFiles, error }`，不修改传入 FileList。
- `buildInquiryUploadBatches(files, maxFiles = 10, maxBytes = 15 * 1024 * 1024)` 返回按原顺序切分的 `File[][]`。
- 上传 API 继续接收 FormData，但不再手动设置 multipart Content-Type。

- [ ] **Step 1: Write failing utility tests**

测试以下行为：识别 `~$锁定.xlsx` 和 `~$锁定.xls`；正常 Excel 文件不被识别为临时文件；临时文件存在时返回错误且保留整批文件；已有附件加本批文件超过 100 个时报错；批次不超过 10 个且每批不超过 15 MB。

- [ ] **Step 2: Run the focused frontend tests and verify the expected failure**

运行 `npm.cmd run test -- --run src/__tests__/inquiry-upload.spec.js`，新增测试应因工具函数不存在或行为不符而失败。

- [ ] **Step 3: Implement upload utilities and page integration**

在 `inquiry-upload.js` 实现文件检查和批次切分；`OrderDetailPage.vue` 在 change 事件中先清空 input、检查空选择、临时文件和 100 个总量限制，发现临时文件时使用明确提示并不调用 API；正常文件逐批调用上传接口，展示“第 N 批/共 M 批”的处理中提示，全部完成后刷新列表。

- [ ] **Step 4: Remove the manual multipart header**

在 `uploadInquiryFiles` 中直接调用 `api.post(url, data)`，由浏览器自动生成 multipart boundary；不改变创建询案接口的既有行为。

- [ ] **Step 5: Run focused frontend tests and build**

运行 `npm.cmd run test -- --run src/__tests__/inquiry-upload.spec.js src/__tests__/inquiry-editor.spec.js` 和 `npm.cmd run build`，全部通过后再进入集成验证。

### Task 3: 文档、集成验证与交付

**Files:**
- Modify: `docs/superpowers/specs/2026-09-22-inquiry-folder-upload-design.md`
- Modify: `docs/superpowers/plans/2026-09-22-inquiry-folder-upload-plan.md`
- Modify: `README.md`

- [ ] **Step 1: Update the design and usage documentation**

补充 100 个附件上限、15 MB 分批规则、Excel 临时文件提醒与“整批阻止”规则，明确嵌套文件夹和空文件夹行为。

- [ ] **Step 2: Run backend and frontend verification**

运行 `pytest backend/tests/test_inquiry_files.py -q`、前端相关 Vitest、`npm.cmd run build` 和 `git diff --check`。

- [ ] **Step 3: Rebuild and smoke-test Docker services**

运行 `docker compose up -d --build frontend backend`，确认前后端容器为 `Up`，访问首页返回 HTTP 200；检查日志中上传失败时能看到明确的 409，而不是静默无请求。

- [ ] **Step 4: Review the diff and commit once**

只暂存本任务新增或修改的文件，不包含用户已有的 `backend/tests/test_erp_kingdee_client.py`、`frontend/src/__tests__/order-detail-layout.spec.js`、`frontend/src/pages/OrderDetailPage.vue` 中无关改动及 `.superpowers/brainstorm/`；全部验证通过后使用中文摘要一次提交，默认不推送远端。

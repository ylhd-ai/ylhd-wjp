<template>
  <n-spin :show="loading" class="order-detail-spin">
    <main v-if="order" class="order-detail">
      <PageScrollFrame>
    <template #fixed>
    <PageContext class="order-detail-context">
<section class="detail-hero detail-hero--context panel">
        <div class="detail-hero-main">
          <div class="detail-headline"><h2>立项号 {{ order.project_no || '待补充立项号' }}</h2></div>
          <div class="detail-status-tags" aria-label="订单状态标签">
            <span class="detail-status-tag phase">当前阶段：<strong>{{ currentPhaseName }}</strong></span>
            <span class="detail-status-tag stage-node">当前节点：<strong>{{ currentStageName }}</strong></span>
            <span class="detail-status-tag state clickable-status" :aria-disabled="!order.status" tabindex="0" @click="openStatusList(order.status)" @keydown.enter="openStatusList(order.status)" @keydown.space.prevent="openStatusList(order.status)">状态：<strong>{{ statusText }}</strong></span>
          </div>
        </div>
        <div class="detail-actions">
          <n-button v-if="order.can_edit_basic_info" size="small" type="primary" @click="openBasicInfoEditor">信息修改</n-button>
          <n-button v-if="canOperateOrder && isActive" size="small" @click="confirmLifecycle('pause')">暂停</n-button>
          <n-button v-if="canOperateOrder && order.status === 'paused'" size="small" type="primary" @click="changeLifecycle('resume')">恢复</n-button>
          <n-button v-if="canOperateOrder && (isActive || order.status === 'paused')" size="small" type="error" secondary @click="confirmLifecycle('terminate')">终止</n-button>
          <n-button v-if="canOperateOrder && order.status === 'terminated' && userStore.role === 'admin'" size="small" type="warning" @click="changeLifecycle('restore')">管理员恢复</n-button>
        </div>
        <section class="detail-summary-grid" aria-label="订单基础信息">
          <div><span>询案号</span><strong>{{ order.inquiry_no || '—' }}</strong></div>
          <div><span>客户</span><strong>{{ order.customer_name || '—' }}</strong></div>
          <div><span>客户等级</span><strong>{{ order.customer_level || '—' }}</strong></div>
          <div><span>数量</span><strong>{{ order.quantity ?? '—' }}</strong></div>
          <div><span>当前处理人</span><strong>{{ order.current_handler_name || '待配置' }}</strong></div>
          <div><span>创建人</span><strong>{{ order.creator_name || order.created_by || '—' }}</strong></div>
          <div><span>创建时间</span><strong>{{ formatTime(order.created_at) }}</strong></div>
          <div><span>更新时间</span><strong>{{ formatTime(order.updated_at) }}</strong></div>
        </section>
      </section>
      </PageContext>
    </template>

      <section class="stage-rail stage-flow panel">
        <div class="panel-heading"><div><span class="section-kicker">订单连续流转</span><h2>阶段进度</h2></div><span class="rail-caption">查看：{{ phaseName }}</span></div>
        <div class="stage-flow-track">
          <div v-for="phase in phaseRail" :key="phase.id" class="stage-flow-item" :class="[phase.state, { selected: phase.id === activePhaseNode }]" :aria-disabled="phase.state === 'pending'" :tabindex="phase.state === 'pending' ? -1 : 0" @click="phase.state !== 'pending' && selectPhase(phase.id)" @keydown.enter="phase.state !== 'pending' && selectPhase(phase.id)" @keydown.space.prevent="phase.state !== 'pending' && selectPhase(phase.id)">
            <span class="stage-flow-node">{{ phase.state === 'done' ? '✓' : phase.id }}</span><strong>{{ phase.name }}</strong><small>{{ phase.state === 'current' ? '进行中' : phase.state === 'done' ? '已完成' : '未开始' }}</small>
          </div>
        </div>
      </section>

      <section v-if="isMaterialStage && canOperateOrder" ref="workspaceRef" class="workspace panel">
        <div class="panel-heading"><div><span class="section-kicker">资料流转阶段操作区</span><h2>询案资料协同与在线编辑</h2><p>询案到提交 ERP 订单前，保留共享资料夹和在线编辑。</p></div><n-tag type="info" round>资料协同中</n-tag></div>
        <div class="workspace-summary"><div><span>关联标识</span><strong>询案 {{ order.inquiry_no || '—' }} · 立项 {{ order.project_no || '待补充' }}</strong></div><div><span>资料协同范围</span><strong>询案发起 → 已提交 ERP 订单</strong></div><div><span>资料状态</span><strong>共享资料夹</strong></div></div>
        <div v-if="isProjectSupplementStage && canCompleteStage" class="project-number-editor">
          <div>
            <span class="section-kicker">立项信息</span>
            <strong>立项号</strong>
            <p>请填写立项号，保存后会显示在订单详情头部，并用于后续 ERP 订单查询。</p>
          </div>
          <n-space align="center">
            <n-input v-model:value="projectNoDraft" maxlength="64" placeholder="请输入立项号" />
            <n-button type="primary" :loading="projectNoSaving" @click="saveProjectNo">保存立项号</n-button>
          </n-space>
        </div>
        <div class="attachment-board">
          <div class="attachment-head"><strong>数据资料汇总</strong><div class="attachment-actions"><label v-if="canUploadFiles" class="upload-trigger">上传文件<input type="file" multiple accept=".xls,.xlsx,.pdf,.docx,.png,.jpg,.jpeg,.zip" @change="uploadFiles" /></label><label v-if="canUploadFiles" class="upload-trigger">上传文件夹<input type="file" multiple webkitdirectory directory accept=".xls,.xlsx,.pdf,.docx,.png,.jpg,.jpeg,.zip" @change="uploadFiles" /></label><n-button v-if="canDownloadFiles && files.length" size="small" :loading="downloadingAll" @click="downloadAllFiles">下载全部资料</n-button></div></div>
                    <div class="file-browser-toolbar">
            <div class="file-breadcrumb" aria-label="资料目录">
              <n-button v-for="crumb in fileBreadcrumbs" :key="crumb.path" text size="small" @click="goToFilePath(crumb.path)">{{ crumb.name }}</n-button>
            </div>
            <n-button v-if="currentFilePath" size="small" secondary @click="goToParentFilePath">返回上级</n-button>
          </div>
          <n-list v-if="fileEntries.folders.length || fileEntries.files.length" bordered class="file-list">
            <n-list-item v-for="folder in fileEntries.folders" :key="`folder-${folder.path}`" class="folder-entry" role="button" tabindex="0" @dblclick="openFileFolder(folder)">
              <div class="file-row"><span class="folder-name">📁 {{ folder.name }}</span><span class="folder-hint">双击打开</span></div>
            </n-list-item>
            <n-list-item v-for="entry in fileEntries.files" :key="entry.file.id">
              <div class="file-row"><span>{{ entry.file.original_name }}</span><n-space size="small"><n-button v-if="canDownloadFiles" size="small" @click="downloadFile(entry.file)">下载</n-button><n-button v-if="entry.file.is_excel && entry.file.can_edit" size="small" type="primary" @click="editExcel(entry.file)">在线编辑</n-button><n-button v-if="entry.file.can_delete" size="small" type="error" secondary @click="confirmRemoveFile(entry.file)">删除</n-button></n-space></div>
            </n-list-item>
          </n-list>
          <n-empty v-else description="暂无附件" size="small" />
        </div>
        <n-alert v-if="editorSaveState === 'saving'" type="info" :show-icon="true">正在保存在线编辑文件，请稍候，保存完成后才能提交。
        </n-alert>
        <n-alert v-else-if="editorSaveState === 'error'" type="error" :show-icon="true">{{ editorSaveError }}
        </n-alert>
        <div class="flow-actions"><n-button v-if="canCompleteStage && !isErpSubmitStage" type="primary" :disabled="editorSaveBlocked" :loading="submitting" @click="onCompleteClick">完成并流转</n-button><n-button v-if="canCompleteStage && specialTargetCodes.length" type="warning" secondary :disabled="editorSaveBlocked" :loading="submitting" @click="onSpecialSkipClick">无需运算</n-button><n-button v-if="canRejectStage && rejectTargets.length" type="error" secondary :disabled="editorSaveBlocked" @click="openReject">驳回</n-button></div>
      </section>

      <section v-else class="flow-only panel">
        <div class="flow-only-main">
          <span class="section-kicker">节点操作</span><h2>{{ currentStageName }}</h2><p>资料已归档。确认当前工作完成后，订单将流转至下一节点。</p>
          <div class="flow-actions"><n-button v-if="canCompleteStage && !isErpSubmitStage" type="primary" :disabled="editorSaveBlocked" :loading="submitting" @click="onCompleteClick">完成并流转</n-button><n-button v-if="canCompleteStage && specialTargetCodes.length" type="warning" secondary :disabled="editorSaveBlocked" :loading="submitting" @click="onSpecialSkipClick">无需运算</n-button><n-button v-if="canRejectStage && rejectTargets.length" type="error" secondary :disabled="editorSaveBlocked" @click="openReject">驳回</n-button></div>
          <div v-if="isProductManufacturingStage" class="mes-operation-stack" data-testid="mes-product-manufacturing">
            <div class="mes-operation-heading"><span class="section-kicker">MES 产品制造</span><span>MES 工单状态为“已完工”或“已结案”时自动流转</span></div>
            <div v-for="mesDetail in mesDetails" :key="mesDetail.workorder_no" class="mes-node-card">
              <div class="mes-node-summary">
                <span><small>MES 生产订单</small><strong>{{ mesDetail.workorder_no || '—' }}</strong></span>
                <span><small>产品</small><strong>{{ mesDetail.material_name || '—' }}</strong></span>
                <span><small>物料编码</small><strong>{{ mesDetail.material_code || '—' }}</strong></span>
                <span><small>需完成</small><strong>{{ mesDetail.plan_qty ?? '—' }}</strong></span>
                <span><small>已完成</small><strong>{{ mesDetail.completed_qty ?? '—' }}</strong></span>
                <span><small>完成进度</small><strong>{{ mesDetail.progress_pct == null ? '—' : mesDetail.progress_pct + '%' }}</strong></span>
                <span><small>工单状态</small><n-tag size="small" :type="mesStatusType(mesDetail.status)">{{ mesDetail.status || '未知' }}</n-tag></span>
              </div>
              <div v-if="mesDetail.procedures?.length" class="mes-route" aria-label="MES 工艺路线">
                <span v-for="point in buildMesRoutePoints(mesDetail)" :key="point.order" class="mes-route-point" :class="'is-' + point.status">
                  <i aria-hidden="true"></i><small>{{ point.name }}</small>
                </span>
              </div>
            </div>
            <div v-if="!mesDetails.length" class="mes-node-card mes-node-empty">暂无数据</div>
          </div>
        </div>
      </section>

      <section v-if="showErpBind" class="panel erp-panel">
        <div class="panel-heading"><div><span class="section-kicker">ERP 订单注入</span><h2>选择金蝶销售订单</h2><p>按立项号 {{ order.project_no || '（未填写）' }} 查询金蝶销售订单，选择一条明细完成本节点。</p></div><n-button size="small" :loading="erpLoading" :disabled="!order.project_no" @click="loadErpCandidates">查询金蝶订单</n-button></div>
        <n-alert v-if="erpError" type="error" :show-icon="true">{{ erpError }}</n-alert>
        <n-alert v-if="erpBindNotice" type="info" :show-icon="true">{{ erpBindNotice }}</n-alert>
        <n-table v-if="erpCandidates.length" size="small" :bordered="false">
          <thead><tr><th>销售订单号</th><th>客户</th><th>物料</th><th>数量</th><th>交期</th><th>审批状态</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="c in erpCandidates" :key="c.fid + '-' + c.entry_id">
              <td>{{ c.bill_no || c.fid }}</td><td>{{ c.customer_name || c.customer_code }}</td><td>{{ c.product_name || c.material_code }}</td><td>{{ c.quantity }}</td><td>{{ c.delivery_date || '—' }}</td><td>{{ erpDocumentStatusLabel(c.document_status) }}</td>
              <td><n-button size="small" type="primary" :loading="submitting" @click="bindCandidate(c)">绑定并流转</n-button></td>
            </tr>
          </tbody>
        </n-table>
        <n-empty v-else-if="erpSearched" description="未查询到候选销售订单" size="small" />
      </section>

      <section v-if="showErpPanel" class="panel erp-panel">
         <div class="panel-heading"><div><span class="section-kicker">ERP 同步</span><h2>金蝶销售订单 {{ erpDetail.sales_order_no || erpDetail.sales_order_fid }}</h2><p class="erp-order-summary" aria-label="销售订单摘要"><span v-for="item in erpOrderSummaryItems" :key="item.label">{{ item.label }}：{{ item.value }}</span></p><small v-if="isErpTrackingStage && !isMaterialKittingStage" class="erp-auto-status">后台自动同步中</small></div><n-button v-if="canRefreshErp" size="small" :loading="erpLoading" @click="runWithPreservedScroll(refreshErp)">手动重试</n-button></div>
        <n-alert v-if="erpDetail.last_error" type="error" :show-icon="true">最近一次同步失败：{{ erpDetail.last_error }}</n-alert>
        <div v-if="isErpTrackingStage" class="erp-sync-monitor" :class="`is-${erpSyncStatus.kind}`" role="status" aria-live="polite">
          <span class="erp-sync-indicator" aria-hidden="true"><span v-if="erpSyncStatus.kind === 'syncing'" class="erpSpinner"></span><span v-else class="erp-sync-dot"></span></span>
          <div class="erp-sync-copy"><strong>{{ erpSyncStatus.label }}</strong><span>{{ erpSyncStatus.detail }}</span><small v-if="erpLastSyncAt">{{ erpLastSyncLabel }}: {{ formatTime(erpLastSyncAt) }}</small></div>
        </div>
        <n-table v-if="showErpSupplyDetails && visibleSupplyDocuments.length" size="small" :bordered="false">
          <thead><tr><th>类别</th><th>单据号</th><th>物料编码</th><th>创建人</th><th>物料</th><th v-if="isMaterialKittingStage">交期</th><th v-else>业务状态</th><th>需求数量</th><th>入库/完成数量</th><th>{{ isProductionPlanStage ? '下达状态' : '状态' }}</th></tr></thead>
          <tbody>
            <tr v-for="doc in visibleSupplyDocuments" :key="doc.id" :style="doc.parent_id ? 'padding-left:16px' : ''">
              <td>{{ docKindLabel(doc) }}</td><td>{{ doc.bill_no }}</td><td>{{ doc.material_code || '—' }}</td><td>{{ doc.creator_name || '—' }}</td><td>{{ doc.material_name || '—' }}</td><td v-if="isMaterialKittingStage">{{ formatErpDeliveryDate(doc.expected_date) }}</td><td v-else>{{ productionBusinessStatusLabel(doc.business_status) }}</td><td>{{ doc.requested_quantity ?? doc.quantity ?? '—' }}</td><td>{{ doc.received_quantity ?? '—' }}</td>
              <td><n-tag size="small" :type="(isProductionPlanStage ? isProductionPlanStatusSatisfied(doc.business_status) : doc.eligible_for_auto_transition) ? 'success' : 'warning'">{{ (isProductionPlanStage ? isProductionPlanStatusSatisfied(doc.business_status) : doc.eligible_for_auto_transition) ? '已满足' : '未满足' }}</n-tag></td>
            </tr>
          </tbody>
        </n-table>
        <n-empty v-else-if="showErpSupplyDetails" :description="isProductionPlanStage ? '暂无数据' : '尚未同步到下推物料明细'" size="small" />
      </section>

      <div class="detail-grid">
        <section class="node-panel panel">
          <div class="panel-heading"><div><span class="section-kicker">{{ phaseName }}</span><h2>阶段节点</h2></div><span class="node-count">{{ phaseStages.length }} 个节点</span></div>
          <div class="node-stack"><article v-for="stage in phaseStages" :key="stage.code" class="node" :class="stageState(stage.code)" :aria-disabled="stageState(stage.code) === 'pending'" :tabindex="stageState(stage.code) !== 'pending' ? 0 : -1" @click="stageState(stage.code) !== 'pending' && openHistoryView(stage.code)" @keydown.enter="stageState(stage.code) !== 'pending' && openHistoryView(stage.code)" @keydown.space.prevent="stageState(stage.code) !== 'pending' && openHistoryView(stage.code)"><span class="node-line"></span><span class="node-marker"></span><div><strong>{{ stage.label }}</strong><p>{{ stageDescription(stage) }}</p>
            </div><n-tag size="small" type="info">{{ stageSourceLabel(stage) }}</n-tag></article></div>
        </section>
        <aside class="side-column">
          <section class="panel branch-card"><span class="section-kicker">订单状态</span><h2>{{ phaseName }}</h2><div class="branch-state"><span>当前节点</span><strong>{{ currentStageName }}</strong><p>{{ isMaterialKittingStage ? (erpDetail?.material_ready ? 'ERP 已齐套，等待人工确认。' : 'ERP 负责同步物料订单，当前阶段由人工确认齐套。') : isErpTrackingStage ? '后台自动同步中。' : '计划订单下推和最终齐套确认由人工完成。' }}</p></div></section>
          <section class="panel history-card"><div class="panel-heading"><div><span class="section-kicker">流转记录</span><h2>流转记录</h2></div></div><div v-if="history.length" class="history-scroll"><div class="history-list"><div v-for="item in history" :key="item.id" class="history-row" :class="{ 'history-row--reject': item.action === 'stage_reject' }"><span></span><div><div class="history-title"><strong>{{ historyText(item) }}</strong><span v-if="item.action === 'stage_reject'" class="history-reject-badge">驳回</span></div><p>{{ formatTime(item.created_at) }} · 执行人：{{ item.operator_name || '—' }}<template v-if="item.action !== 'stage_reject' && historyComment(item)"> · {{ historyComment(item) }}</template></p><p v-if="item.action === 'stage_reject' && historyComment(item)" class="history-reject-reason"><span>驳回原因</span>{{ historyComment(item) }}</p></div></div></div></div><n-empty v-else-if="showErpSupplyDetails" description="暂无流转记录" size="small" /></section>
        </aside>
      </div>
    </PageScrollFrame>
  </main>
    <n-modal v-model:show="showHistoryView" :mask-closable="false" preset="card" style="width: min(1100px, 94vw)" title="节点历史查看" @close="closeHistoryView">
      <n-spin :show="historyViewLoading">
        <n-alert v-if="historyViewError" type="error" :show-icon="true">{{ historyViewError }}</n-alert>
        <div v-else-if="historyView" class="history-view-panel">
          <div class="history-view-heading"><div><span class="section-kicker">只读回溯</span><h3>{{ historyStageLabel() }}</h3></div><n-tag :type="historyView.stage.state === 'current' ? 'info' : 'success'">{{ historyView.stage.state === 'current' ? '当前节点' : historyView.stage.state === 'skipped' ? '已跳过' : '已流转' }}</n-tag></div>
          <p class="history-view-meta">进入时间：{{ formatTime(historyView.stage.entered_at) }} · 完成时间：{{ formatTime(historyView.stage.completed_at) }}</p>
          <section v-if="historyView.history?.length" class="history-view-section"><h4>本节点流转记录</h4><div class="history-list"><div v-for="item in historyView.history" :key="item.id" class="history-row"><span></span><div><strong>{{ historyText(item) }}</strong><p>{{ formatTime(item.created_at) }} · 执行人：{{ item.operator_name || '—' }}</p></div></div></div></section><section v-if="historyView.content_type === 'erp'" class="history-view-section">
            <h4>ERP 原始卡片</h4>
            <template v-if="historyView.erp?.bound">
              <div class="history-view-erp-details">
                <div><span>销售订单号</span><strong>{{ historyView.erp.sales_order_no || '—' }}</strong></div>
                <div><span>立项号</span><strong>{{ historyView.erp.project_no || '—' }}</strong></div>
                <div><span>下单日期</span><strong>{{ historyView.erp.order_date || '—' }}</strong></div>
                <div><span>客户代码</span><strong>{{ historyView.erp.customer_code || '—' }}</strong></div>
                <div><span>客户等级</span><strong>{{ historyView.erp.customer_grade || '—' }}</strong></div>
                <div><span>销售部门</span><strong>{{ historyView.erp.business_unit || '—' }}</strong></div>
                <div><span>销售员</span><strong>{{ historyView.erp.salesperson || '—' }}</strong></div>
                <div><span>产品名称</span><strong>{{ historyView.erp.product_name || '—' }}</strong></div>
                <div><span>规格</span><strong>{{ historyView.erp.specification || '—' }}</strong></div>
                <div><span>物料编码</span><strong>{{ historyView.erp.material_code || '—' }}</strong></div>
                <div><span>数量</span><strong>{{ historyView.erp.quantity ?? '—' }}</strong></div>
                <div><span>已出库数量</span><strong>{{ historyView.erp.shipped_quantity ?? '—' }}</strong></div>
                <div><span>剩余数量</span><strong>{{ historyView.erp.remaining_quantity ?? '—' }}</strong></div>
                <div><span>交期</span><strong>{{ formatErpDeliveryDate(historyView.erp.delivery_date) }}</strong></div>
                <div><span>单据状态</span><strong>{{ erpDocumentStatusLabel(historyView.erp.document_status) }}</strong></div>
                <div><span>MRP 运算状态</span><strong>{{ erpMrpStatusLabel(historyView.erp.mrp_status) }}</strong></div>
              </div>
              <n-table v-if="historyErpSupplyDocuments.length" size="small" :bordered="false" class="history-erp-table">
                <thead><tr><th>类别</th><th>单据号</th><th>物料编码</th><th>物料</th><th>需求数量</th><th>入库/完成数量</th><th>交期</th><th>单据状态</th><th>业务状态</th><th>{{ historyView.stage.code === 'pmc_production_plan_released' ? '下达状态' : '齐套状态' }}</th></tr></thead>
                <tbody><tr v-for="doc in historyErpSupplyDocuments" :key="doc.id"><td>{{ docKindLabel(doc) }}</td><td>{{ doc.bill_no || '—' }}</td><td>{{ doc.material_code || '—' }}</td><td>{{ doc.material_name || '—' }}</td><td>{{ doc.requested_quantity ?? doc.quantity ?? '—' }}</td><td>{{ doc.received_quantity ?? '—' }}</td><td>{{ formatErpDeliveryDate(doc.expected_date) }}</td><td>{{ erpDocumentStatusLabel(doc.document_status_code) }}</td><td>{{ productionBusinessStatusLabel(doc.business_status) }}</td><td><n-tag size="small" :type="(historyView.stage.code === 'pmc_production_plan_released' ? isProductionPlanStatusSatisfied(doc.business_status) : doc.eligible_for_auto_transition) ? 'success' : 'warning'">{{ (historyView.stage.code === 'pmc_production_plan_released' ? isProductionPlanStatusSatisfied(doc.business_status) : doc.eligible_for_auto_transition) ? '已满足' : '未满足' }}</n-tag></td></tr></tbody>
              </n-table>
            </template>
            <n-empty v-else description="暂无 ERP 数据" size="small" />
          </section>
          <section v-if="historyView.content_type === 'mes'" class="history-view-section"><h4>MES 产品制造卡片</h4><div v-if="historyView.mes?.length" class="history-view-mes-list"><div v-for="mesDetail in historyView.mes" :key="mesDetail.workorder_no" class="mes-node-card"><div class="mes-node-summary"><span><small>MES 生产订单</small><strong>{{ mesDetail.workorder_no || '—' }}</strong></span><span><small>产品</small><strong>{{ mesDetail.material_name || '—' }}</strong></span><span><small>物料编码</small><strong>{{ mesDetail.material_code || '—' }}</strong></span><span><small>需完成</small><strong>{{ mesDetail.plan_qty ?? '—' }}</strong></span><span><small>已完成</small><strong>{{ mesDetail.completed_qty ?? '—' }}</strong></span><span><small>完成进度</small><strong>{{ mesDetail.progress_pct == null ? '—' : mesDetail.progress_pct + '%' }}</strong></span><span><small>工单状态</small><n-tag size="small" :type="mesStatusType(mesDetail.status)">{{ mesDetail.status || '未知' }}</n-tag></span></div><div v-if="mesDetail.procedures?.length" class="mes-route"><span v-for="point in buildMesRoutePoints(mesDetail)" :key="point.order" class="mes-route-point" :class="'is-' + point.status"><i aria-hidden="true"></i><small>{{ point.name }}</small></span></div></div></div><n-empty v-else description="暂无 MES 数据" size="small" /></section>
          <section v-if="historyView.content_type === 'inquiry_files' && historyView.stage.state === 'done'" class="history-view-section"><h4>询案资料汇总（只读）</h4><n-list v-if="historyView.files?.length" bordered><n-list-item v-for="file in historyView.files" :key="file.id"><div class="history-file-row"><span>{{ file.original_name }}</span><small>资料来源：{{ file.stage_name || file.stage_code || '—' }} · {{ file.relative_path }} · {{ file.size_bytes }} bytes · v{{ file.current_version }}</small><n-button v-if="file.can_download" size="small" type="primary" @click="downloadHistoryViewFile(file)">下载</n-button></div></n-list-item></n-list><n-empty v-else description="暂无询案资料" size="small" /></section>
        </div>
      </n-spin>
    </n-modal>
    <n-modal v-model:show="showBasicInfoEditor" :mask-closable="false"><n-card title="信息修改" style="width:520px"><div class="basic-info-form"><n-form-item label="客户" required><n-input v-model:value="customerNameDraft" maxlength="128" placeholder="请输入客户名称" /></n-form-item><n-form-item label="客户等级"><n-input v-model:value="customerLevelDraft" maxlength="64" placeholder="请输入客户等级" /></n-form-item><n-form-item label="数量"><n-input-number v-model:value="quantityDraft" :min="0" :precision="4" placeholder="请输入数量" /></n-form-item></div><n-space justify="end"><n-button @click="showBasicInfoEditor=false">取消</n-button><n-button type="primary" :loading="basicInfoSaving" :disabled="!customerNameDraft.trim()" @click="saveBasicInfo">保存</n-button></n-space></n-card></n-modal>
     <n-modal v-model:show="showReject" :mask-closable="false"><n-card title="驳回当前节点" style="width:520px"><n-form-item label="驳回目标" required><n-select v-model:value="rejectTarget" :options="rejectTargetOptions" placeholder="请选择驳回目标节点" /></n-form-item><n-form-item label="驳回理由" required><n-input v-model:value="rejectReason" type="textarea" placeholder="请填写驳回理由" /></n-form-item><n-space justify="end"><n-button @click="showReject=false">取消</n-button><n-button type="error" :disabled="editorSaveBlocked || !rejectReason.trim() || !rejectTarget" :loading="submitting" @click="rejectStage">确认驳回</n-button></n-space></n-card></n-modal>
     <n-modal v-model:show="showCompleteTarget" :mask-closable="false"><n-card :title="completeTransitionKey === 'skip' ? '选择“无需运算”目标' : '选择流转目标'" style="width:520px"><n-form-item label="目标节点" required><n-select v-model:value="completeTarget" :options="completeTargetOptions" :placeholder="completeTransitionKey === 'skip' ? '请选择跳过运算后的目标节点' : '请选择完成后的目标节点'" /></n-form-item><n-space justify="end"><n-button @click="showCompleteTarget=false">取消</n-button><n-button type="primary" :disabled="editorSaveBlocked || !completeTarget" :loading="submitting" @click="completeStage(completeTarget, completeTransitionKey)">{{ completeTransitionKey === 'skip' ? '确认无需运算' : '确认流转' }}</n-button></n-space></n-card></n-modal>
    <n-modal v-model:show="showEditor" :mask-closable="false" :close-on-esc="false" style="width:92vw"><n-card :title="editingFile?.original_name || '在线编辑'" closable @close="requestEditorClose"><InquiryExcelEditor v-if="editingFile" ref="editorRef" :order-id="props.id" :file-id="editingFile.id" @close-requested="handleEditorCloseRequested" /></n-card></n-modal>
  </n-spin>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NAlert, NButton, NCard, NEmpty, NFormItem, NInput, NInputNumber, NList, NListItem, NModal, NSelect, NSpace, NSpin, NTag, useDialog, useMessage } from 'naive-ui'
import { flowCompletionMessage } from '../components/ContinuousFlow.vue'
import InquiryExcelEditor from '../components/InquiryExcelEditor.vue'
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { changeOrderLifecycle, completeInquiryStage, deleteInquiryFile, downloadAllInquiryFiles, downloadInquiryFile, getInquiryEditorSessions, getOrder, getOrderHistory, getOrderHistoryView, downloadHistoryFile, listInquiryFiles, rejectInquiryStage, updateOrderBasicInfo, updateProjectNo, uploadInquiryFiles } from '../api/orders'
import { autoBindErpSalesOrder } from '../api/erpOrders'
import { bindErpSalesOrder, getErpCandidates, getErpDetail, refreshErpSync } from '../api/erpOrders'
import { getMesDetail } from '../api/mes'
import { buildMesRoutePoints } from '../utils/mes-display'
import { formatDateTime } from '../utils/time'
import { phaseLabels, stageLabels, workflowStages } from '../utils/workflow-stages'
import { resolveOrderDetailReturnTo } from '../utils/order-navigation'
import { useUserStore } from '../stores/user'
import { buildDirectoryEntries } from '../utils/inquiry-file-browser'
import { buildInquiryUploadBatches, inspectInquiryUploadFiles } from '../utils/inquiry-upload'
import { runWithPreservedScroll } from '../utils/scroll-position'
import { isProductionPlanStatusSatisfied } from '../utils/erp-status'
import { clearPageHeaderAction, setPageHeaderAction } from '../utils/page-header-action'

const props = defineProps({ id: [String, Number] })
const route = useRoute(); const router = useRouter(); const message = useMessage(); const dialog = useDialog(); const userStore = useUserStore()
const order = ref(null), history = ref([]), files = ref([]), loading = ref(true), submitting = ref(false), showReject = ref(false), rejectReason = ref(''), rejectTarget = ref(null), showCompleteTarget = ref(false), completeTarget = ref(null), completeTransitionKey = ref(null), showEditor = ref(false), editingFile = ref(null), projectNoDraft = ref(''), projectNoSaving = ref(false), showBasicInfoEditor = ref(false), basicInfoSaving = ref(false), customerNameDraft = ref(''), customerLevelDraft = ref(''), quantityDraft = ref(null)
const erpBindNotice = ref('')
const editorRef = ref(null), editorClosing = ref(false), editorSaveState = ref('ready'), editorSaveError = ref('')
const erpDetail = ref(null), erpCandidates = ref([]), erpSearched = ref(false), erpLoading = ref(false), erpError = ref('')
const mesDetails = ref([])
const showHistoryView = ref(false), historyViewLoading = ref(false), historyViewError = ref(''), historyView = ref(null), selectedHistoryStage = ref(null), selectedPhaseNode = ref(null)
const downloadingAll = ref(false)
const currentFilePath = ref('')
const materialStages = new Set(workflowStages.filter(stage => stage.phaseId < 3).map(stage => stage.code))
const stages = workflowStages.map(stage => ({ ...stage, node: stage.phaseId, source: stage.statusSource }))
const stageSourceLabels = { manual: '人工', erp: 'ERP', mes: 'MES', auto: '系统' }
const stageSourceOrder = ['erp', 'manual', 'mes', 'auto']
const stageCompletionModes = computed(() => order.value?.stage_completion_modes || {})
function stageSourceLabel(stage) {
  const configuredModes = stageCompletionModes.value[stage.code]
  if (Array.isArray(configuredModes) && configuredModes.length) {
    return stageSourceOrder.filter(mode => configuredModes.includes(mode)).map(mode => stageSourceLabels[mode]).join(' + ')
  }
  if (stage.code === 'product_manufacturing') return stageSourceLabels.mes
  if (stage.code === 'material_kitting_confirmed') return 'ERP + 人工'
  return stageSourceLabels[stage.source] || stageSourceLabels.manual
}
const labels = stageLabels
const isProductionPlanStage = computed(() => order.value?.current_stage_code === 'pmc_production_plan_released')
const showErpMaterialDetails = computed(() => isMaterialKittingStage.value)
const showErpSupplyDetails = computed(() => isMaterialKittingStage.value || isProductionPlanStage.value)
const phaseNames = [1, 2, 3, 4, 5, 6].map(id => phaseLabels[id])
const erpSyncState = ref('waiting')
const erpLastSyncAt = computed(() => erpDetail.value?.last_material_sync_at || erpDetail.value?.last_status_sync_at || null)
function formatErpDeliveryDate(value) {
  const text = String(value ?? '').trim()
  if (!text) return '—'
  const match = text.match(/^\d{4}-\d{2}-\d{2}/)
  return match ? match[0] : text.split('T')[0] || '—'
}
const erpOrderSummaryItems = computed(() => {
  const detail = erpDetail.value || {}
  return [
    ['客户代码', detail.customer_code],
    ['等级', detail.customer_grade],
    ['数量', detail.quantity],
    ['销售部门', detail.business_unit],
    ['销售员', detail.salesperson],
    ['物料编码', detail.material_code],
    ['物料名称', detail.product_name],
    ['交期', formatErpDeliveryDate(detail.delivery_date)],
  ].map(([label, value]) => ({ label, value: value ?? '—' }))
})
const erpLastSyncLabel = 'ERP 最近同步'
const erpSyncStatus = computed(() => {
  if (erpDetail.value?.last_error) return { kind: 'error', label: 'ERP 同步异常', detail: erpDetail.value.last_error }
  if (isMaterialKittingStage.value && erpDetail.value?.material_ready) return { kind: 'success', label: 'ERP 已齐套，待人工确认', detail: 'ERP 采购、委外订单均已满足齐套条件，请人工确认。' }
  if (erpSyncState.value === 'syncing') return { kind: 'syncing', label: '正在同步 ERP 数据', detail: '正在获取最新订单与物料状态。' }
  if (erpSyncState.value === 'success') return { kind: 'success', label: 'ERP 同步完成', detail: '页面已刷新本次同步结果。' }
  if (erpSyncState.value === 'request-error') return { kind: 'error', label: 'ERP 同步状态读取失败', detail: '无法读取最新同步结果，请稍后刷新页面。' }
  return { kind: 'waiting', label: 'ERP 数据待同步', detail: '订单进入该节点后会自动获取 ERP 数据。' }
})
const visibleSupplyDocuments = computed(() => {
  const documents = erpDetail.value?.supply_documents || []
  if (isMaterialKittingStage.value) return documents.filter(doc => ['purchase_order', 'outsource_order'].includes(doc.document_kind))
  if (isProductionPlanStage.value) return documents.filter(doc => doc.document_kind === 'production_order')
  return []
})
const historyErpSupplyDocuments = computed(() => {
  const documents = historyView.value?.erp?.supply_documents || []
  const stageCode = historyView.value?.stage?.code
  if (stageCode === 'material_kitting_confirmed') return documents.filter(doc => ['purchase_order', 'outsource_order'].includes(doc.document_kind))
  if (stageCode === 'pmc_production_plan_released') return documents.filter(doc => doc.document_kind === 'production_order')
  return []
})
const fileEntries = computed(() => buildDirectoryEntries(files.value, currentFilePath.value))
const fileBreadcrumbs = computed(() => {
  const parts = currentFilePath.value ? currentFilePath.value.split('/') : []
  return [{ name: '全部资料', path: '' }, ...parts.map((name, index) => ({ name, path: parts.slice(0, index + 1).join('/') }))]
})
const isMaterialStage = computed(() => materialStages.has(order.value?.current_stage_code)); const isProductManufacturingStage = computed(() => order.value?.current_stage_code === 'product_manufacturing'); const isProjectSupplementStage = computed(() => order.value?.current_stage_code === 'project_form_supplement'); const isErpSubmitStage = computed(() => order.value?.current_stage_code === 'erp_order_submitted'); const showErpBind = computed(() => isErpSubmitStage.value && canCompleteStage.value); const canRefreshErp = computed(() => userStore.role === 'admin' && Boolean(erpDetail.value?.last_error)); const docKinds = { purchase_requisition: '采购申请', purchase_order: '采购订单', outsource_order: '委外订单', production_order: '自制订单' }; const erpDocumentStatusLabels = { A: '暂存', B: '创建', C: '已审核', D: '重新审核', E: '已关闭', Z: '作废' }; function erpDocumentStatusLabel(status) { const normalized = String(status ?? '').trim().toUpperCase(); return erpDocumentStatusLabels[normalized] || status || '—' } function erpMrpStatusLabel(status) { const normalized = String(status ?? '').trim(); if (!normalized) return '—'; const labels = { '1': '\u5df2\u8fd0\u7b97', '0': '\u672a\u8fd0\u7b97', Y: '\u5df2\u8fd0\u7b97', N: '\u672a\u8fd0\u7b97', TRUE: '\u5df2\u8fd0\u7b97', FALSE: '\u672a\u8fd0\u7b97' }; return labels[normalized.toUpperCase()] || (/[^\x00-\x7F]/.test(normalized) ? normalized : '\u672a\u77e5\u72b6\u6001') } function productionBusinessStatusLabel(status) { const labels = { '1': '计划', '2': '计划确认', '3': '下达', '4': '开工', '5': '完工', '6': '结案', '7': '结算' }; const normalized = String(status ?? '').trim(); return labels[normalized] || (normalized || '—') } function docKindLabel(doc) { return (docKinds[doc.document_kind] || doc.document_kind) + (doc.parent_id ? ' └' : '') } const canOperateOrder = computed(() => order.value?.can_operate_order); const canDownloadFiles = computed(() => order.value?.can_download_files); const canEditFiles = computed(() => order.value?.can_edit_files); const canUploadFiles = computed(() => order.value?.can_upload_files); const canCompleteStage = computed(() => order.value?.can_complete_stage); const canRejectStage = computed(() => order.value?.can_reject_stage); const isActive = computed(() => ['pending','in_progress'].includes(order.value?.status)); const currentStageName = computed(() => labels[order.value?.current_stage_code] || '—'); const currentPhaseName = computed(() => phaseNames[(order.value?.current_node_id || 1) - 1] || '—'); const activePhaseNode = computed(() => selectedPhaseNode.value || order.value?.current_node_id || 1); const phaseName = computed(() => phaseNames[activePhaseNode.value - 1] || '—'); const statusText = computed(() => ({in_progress:'进行中',pending:'进行中',paused:'已暂停',terminated:'已终止',completed:'结案完成'}[order.value?.status] || order.value?.status)); const statusType = computed(() => order.value?.status === 'completed' ? 'success' : order.value?.status === 'terminated' ? 'error' : order.value?.status === 'paused' ? 'warning' : 'info')
const erpTrackingStages = new Set(['erp_order_reviewed', 'pmc_calculation_complete', 'pmc_production_plan_released', 'material_kitting_confirmed'])
const isMaterialKittingStage = computed(() => order.value?.current_stage_code === 'material_kitting_confirmed')
const isErpTrackingStage = computed(() => erpTrackingStages.has(order.value?.current_stage_code))
const showErpPanel = computed(() => Boolean(erpDetail.value?.bound) && (isErpTrackingStage.value || showErpSupplyDetails.value))
const editorSaveBlocked = computed(() => editorSaveState.value !== 'ready')
const completionTargets = computed(() => order.value?.completion_target_stage_codes || [])
const specialTargetCodes = computed(() => order.value?.special_target_stage_codes?.skip || [])
const rejectTargets = computed(() => order.value?.reject_target_stage_codes || [])
const toStageOption = code => ({ label: labels[code] || code, value: code })
const completeTargetOptions = computed(() => (completeTransitionKey.value === 'skip' ? specialTargetCodes.value : completionTargets.value).map(toStageOption))
const rejectTargetOptions = computed(() => rejectTargets.value.map(toStageOption))
const isOrderCompleted = computed(() => order.value?.status === 'completed')
const phaseRail = computed(() => {
  if (isOrderCompleted.value) return phaseNames.map((name, index) => ({ id: index + 1, name, state: 'done', stageCode: stages.filter(stage => stage.node === index + 1).at(-1)?.code }))
  const currentNode = order.value?.current_node_id || 1
  return phaseNames.map((name, index) => {
    const node = index + 1
    const nodeStages = stages.filter(stage => stage.node === node)
    const state = node < currentNode ? 'done' : node === currentNode ? 'current' : 'pending'
    const stageCode = node === currentNode ? order.value?.current_stage_code : nodeStages.filter(stage => stageState(stage.code) !== 'pending').at(-1)?.code
    return { id: node, name, state, stageCode }
  })
})
const phaseStages = computed(() => stages.filter(stage => stage.node === activePhaseNode.value))
const currentStageIndex = computed(() => stages.findIndex(stage => stage.code === order.value?.current_stage_code))
function historyStageCanOpen(code) {
  return Boolean(code) && stageState(code) !== 'pending'
}
async function openHistoryView(stageCode) {
  if (!historyStageCanOpen(stageCode)) return
  selectedHistoryStage.value = stageCode
  showHistoryView.value = true
  historyViewLoading.value = true
  historyViewError.value = ''
  historyView.value = null
  try {
    historyView.value = (await getOrderHistoryView(props.id, stageCode)).data
  } catch (error) {
    historyViewError.value = error.response?.data?.detail || '历史节点数据加载失败'
  } finally {
    historyViewLoading.value = false
  }
}
function selectPhase(node) {
  if (phaseRail.value.find(phase => phase.id === node)?.state === 'pending') return
  selectedPhaseNode.value = node
}
function openStatusList(status) {
  if (!status) return
  router.push({ path: '/orders', query: { status, page: 1, page_size: 20 } })
}

function saveHistoryFileBlob(blob, fileName) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  link.style.display = 'none'
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
}
async function historyFileErrorMessage(error) {
  const payload = error.response?.data
  if (payload instanceof Blob) {
    try {
      const detail = JSON.parse(await payload.text())?.detail
      if (detail) return detail
    } catch (_) {
      // Keep the generic error below for non-JSON file responses.
    }
  }
  return payload?.detail || '资料操作失败'
}
async function downloadHistoryViewFile(file) {
  try {
    const response = await downloadHistoryFile(props.id, file.id, file.version_id)
    saveHistoryFileBlob(response.data, file.original_name)
    message.success('资料下载已开始')
  } catch (error) {
    message.error(await historyFileErrorMessage(error))
  }
}
function closeHistoryView() {
  showHistoryView.value = false
  historyView.value = null
  selectedHistoryStage.value = null
  historyViewError.value = ''
}
function historyStageLabel() {
  return historyView.value?.stage?.label || labels[selectedHistoryStage.value] || '—'
}
function isSkippedStage(code) {
  const index = stages.findIndex(stage => stage.code === code)
  if (index < 0) return false
  return history.value.some(item => {
    if (item.action !== 'stage_skip') return false
    const fromIndex = stages.findIndex(stage => stage.code === item.from_stage_code)
    const toIndex = stages.findIndex(stage => stage.code === item.to_stage_code)
    return fromIndex >= 0 && toIndex > fromIndex && index >= fromIndex && index < toIndex
  })
}
function isSkipOriginStage(code) {
  return history.value.some(item => item.action === 'stage_skip' && item.from_stage_code === code)
}
function stageState(code) {
  if (isSkippedStage(code)) return 'skipped'
  if (isOrderCompleted.value) return 'done'
  const index = stages.findIndex(stage => stage.code === code)
  return index < currentStageIndex.value ? 'done' : index === currentStageIndex.value ? 'current' : 'pending'
}
function isErpMrpCompleted(status) {
  const normalized = String(status ?? '').trim().toLowerCase()
  return ['1', 'true', 'y', 'yes', 'completed', 'complete', 'done', '已运算', '已完成'].includes(normalized)
}
function erpStageResult(stage) {
  const code = stage.code
  if (code === 'material_kitting_confirmed') return materialReadinessLabel()
  const status = String(
    code === 'erp_order_reviewed' ? erpDetail.value?.document_status : erpDetail.value?.mrp_status,
  ).trim().toUpperCase()
  if (code === 'erp_order_reviewed') return status === 'C' ? '已通过' : '待审批'
  if (code === 'pmc_calculation_complete') return isErpMrpCompleted(status) ? '已运算' : '未运算'
  return stageState(code) === 'current' ? '后台自动同步中' : '由 ERP 自动判断'
}
function materialReadinessLabel() {
  if (erpDetail.value?.material_ready) return 'ERP 已齐套，待人工确认'
  if (erpDetail.value?.supply_documents?.length) return 'ERP 未齐套'
  return '待同步 ERP 物料数据'
}
function mesStatusType(status) {
  if (status === '已完工' || status === '已结案') return 'success'
  if (status === '未完工') return 'warning'
  return 'default'
}
function stageDescription(stage) {
  const state = stageState(stage.code)
  if (stage.source === 'erp') {
    const erpResult = erpStageResult(stage)
    if (state === 'skipped' && erpResult !== '已运算') return isSkipOriginStage(stage.code) ? '无需运算' : '跳过'
    return erpResult
  }
  if (state === 'skipped') return isSkipOriginStage(stage.code) ? '无需运算' : '跳过'
  if (stage.code === 'material_kitting_confirmed') return materialReadinessLabel()
  return state === 'current' ? '当前待处理' : state === 'done' ? '已完成' : '未到达'
}
function formatTime(value) { return formatDateTime(value) }
function openFileFolder(folder) { currentFilePath.value = folder.path }
function goToFilePath(path) { currentFilePath.value = path }
function goToParentFilePath() {
  const parts = currentFilePath.value.split('/').filter(Boolean)
  parts.pop()
  currentFilePath.value = parts.join('/')
}
function historyText(item) {
  const from = labels[item.from_stage_code] || '订单'
  const to = labels[item.to_stage_code] || item.action
  if (item.action === 'stage_skip') return from === to ? `${from}（无需运算）` : `${from} → ${to}（无需运算）`
  return from === to ? from : `${from} → ${to}`
}
function historyComment(item) {
  if (item.action === 'stage_skip') return ''
  const comment = (item.comment || '').trim()
  const normalized = comment.replace(/\s*->\s*/g, ' → ')
  return comment && normalized !== historyText(item) ? comment : ''
}
function goBack() { router.push(resolveOrderDetailReturnTo(route.query.return_to)) }
const pageHeaderOwner = Symbol('order-detail')
function openBasicInfoEditor() {
   customerNameDraft.value = order.value?.customer_name || ''
   customerLevelDraft.value = order.value?.customer_level || ''
   quantityDraft.value = order.value?.quantity ?? null
   showBasicInfoEditor.value = true
 }
async function saveBasicInfo() {
   if (!customerNameDraft.value.trim()) {
     message.error('请输入客户名称')
     return
   }
   basicInfoSaving.value = true
   try {
     const response = await updateOrderBasicInfo(props.id, {
       customer_name: customerNameDraft.value.trim(),
       customer_level: customerLevelDraft.value.trim() || null,
       quantity: quantityDraft.value,
     })
     order.value = {
       ...order.value,
       customer_name: response.data.customer_name,
       customer_level: response.data.customer_level,
       quantity: response.data.quantity,
       updated_at: response.data.updated_at,
     }
     showBasicInfoEditor.value = false
     message.success('信息已保存')
   } catch (error) {
     message.error(error.response?.data?.detail || '信息保存失败')
   } finally {
     basicInfoSaving.value = false
   }
 }
function requestEditorClose() {
  if (editorSaveState.value === 'saving') return
  if (editorRef.value?.requestClose) {
    editorRef.value.requestClose()
    return
  }
  handleEditorCloseRequested()
}
function handleEditorCloseRequested() {
  if (editorSaveState.value === 'saving') return
  editorSaveState.value = 'saving'
  editorSaveError.value = ''
  showEditor.value = false
  void waitForEditorSaved()
}
async function waitForEditorSaved() {
  if (editorClosing.value) return
  editorClosing.value = true
  try {
    for (let attempt = 0; attempt < 20; attempt += 1) {
      const response = await getInquiryEditorSessions(props.id)
      const session = response.data.find(item => item.file_id === Number(editingFile.value?.id))
      if (!session || (!session.is_open && !session.has_unsaved_changes && !session.last_error)) {
        editorSaveState.value = 'ready'
        message.success('文件已保存，可以继续提交')
        return
      }
      await new Promise(resolve => window.setTimeout(resolve, 500))
    }
    editorSaveState.value = 'error'
    editorSaveError.value = '文件保存状态暂未确认，请重新打开编辑器确认后再提交。'
  } catch (error) {
    editorSaveState.value = 'error'
    editorSaveError.value = error.response?.data?.detail || '无法确认文件保存状态，请稍后重试。'
  } finally {
    editorClosing.value = false
  }
}
async function saveProjectNo() { const projectNo = projectNoDraft.value.trim(); if (!projectNo) { message.error('请输入立项号'); return } projectNoSaving.value = true; try { await updateProjectNo(props.id, projectNo); message.success('立项号已保存'); await load() } catch (e) { message.error(e.response?.data?.detail || '保存立项号失败') } finally { projectNoSaving.value = false } }
async function load() {
  loading.value = true
  try {
    const [o, h] = await Promise.all([getOrder(props.id), getOrderHistory(props.id)])
    const previousPhaseNode = order.value?.current_node_id
    order.value = o.data
    if (!selectedPhaseNode.value || previousPhaseNode !== order.value.current_node_id) {
      selectedPhaseNode.value = order.value.current_node_id || 1
    }
    projectNoDraft.value = order.value.project_no || ''
    history.value = h.data
    files.value = isMaterialStage.value && order.value?.can_operate_order ? (await listInquiryFiles(props.id)).data : []
    if (currentFilePath.value && !files.value.some(file => {
      const path = String(file.relative_path || file.original_name || '').replaceAll('\\', '/')
      return path === currentFilePath.value || path.startsWith(`${currentFilePath.value}/`)
    })) currentFilePath.value = ''
    if (showErpBind.value && !erpSearched.value) await loadErpAutoBinding()
    const mesResponse = await getMesDetail(props.id).catch(() => ({ data: { items: [] } }))
    mesDetails.value = mesResponse.data?.items || []
    await loadErpDetail()
    if (isErpTrackingStage.value) erpSyncState.value = erpDetail.value?.last_error ? 'request-error' : 'success'
  } catch (e) {
    message.error(e.response?.data?.detail || '加载失败')
  } finally {
    loading.value = false
  }
}
async function loadErpDetail() { try { erpDetail.value = (await getErpDetail(props.id)).data } catch { erpDetail.value = { bound: false } } }
async function loadErpAutoBinding() {
  erpLoading.value = true; erpError.value = ''; erpBindNotice.value = ''
  try {
    const result = (await autoBindErpSalesOrder(props.id)).data
    erpCandidates.value = result.candidates || []; erpSearched.value = true
    erpBindNotice.value = { multiple_matches: '\u627e\u5230\u591a\u4e2a\u63a8\u8350\u7269\u6599\uff0c\u8bf7\u9009\u62e9', no_keyword_match: '\u672a\u627e\u5230\u63a8\u8350\u7269\u6599\uff0c\u8bf7\u4ece\u5168\u90e8\u8ba2\u5355\u4e2d\u9009\u62e9', no_candidates: '\u672a\u67e5\u8be2\u5230\u53ef\u9009\u9500\u552e\u8ba2\u5355' }[result.mode] || ''
    if (result.mode === 'auto_bound') { message.success(result.detail || '\u5df2\u81ea\u52a8\u7ed1\u5b9a ERP \u9500\u552e\u8ba2\u5355'); await load() }
  } catch (e) { erpError.value = e.response?.data?.detail || '\u81ea\u52a8\u83b7\u53d6\u91d1\u8776\u8ba2\u5355\u5931\u8d25' }
  finally { erpLoading.value = false }
}

async function loadErpCandidates() { erpLoading.value = true; erpError.value = ''; try { erpCandidates.value = (await getErpCandidates(props.id)).data; erpSearched.value = true } catch (e) { erpError.value = e.response?.data?.detail || '查询金蝶订单失败' } finally { erpLoading.value = false } }
async function bindCandidate(candidate) { erpError.value = ''; try { const r = await bindErpSalesOrder(props.id, { sales_order_fid: candidate.fid, sales_order_entry_id: candidate.entry_id }); message.success(r.data.detail || '已绑定'); await load() } catch (e) { erpError.value = e.response?.data?.detail || '绑定失败' } }
async function refreshErp() {
  erpLoading.value = true
  erpSyncState.value = 'syncing'
  try {
    const r = await refreshErpSync(props.id)
    if (r.data.status === 'failed') {
      message.error(r.data.detail || 'ERP 同步失败，请稍后重试')
      await load()
      return
    }
    message.success(r.data.detail || (r.data.status === 'advanced' ? '已自动流转' : '金蝶条件尚未满足，继续等待'))
    await load()
  } catch (e) {
    erpSyncState.value = 'request-error'
    message.error(e.response?.data?.detail || '刷新失败')
  } finally {
    erpLoading.value = false
  }
}
function onCompleteClick() { if (editorSaveBlocked.value) return; completeTransitionKey.value = null; if (completionTargets.value.length > 1) { completeTarget.value = null; showCompleteTarget.value = true; return } completeStage(completionTargets.value[0] || null) }
function onSpecialSkipClick() { if (editorSaveBlocked.value || !specialTargetCodes.value.length) return; completeTransitionKey.value = 'skip'; completeTarget.value = specialTargetCodes.value.length === 1 ? specialTargetCodes.value[0] : null; showCompleteTarget.value = true }
function openReject() { if (editorSaveBlocked.value) return; rejectTarget.value = rejectTargets.value.length === 1 ? rejectTargets.value[0] : null; rejectReason.value = ''; showReject.value = true }
async function completeStage(targetStageCode, transitionKey = null) { if (editorSaveBlocked.value) return; submitting.value=true; try { const payload = targetStageCode ? { target_stage_code: targetStageCode } : {}; if (transitionKey) payload.transition_key = transitionKey; const r=await completeInquiryStage(props.id, payload); showCompleteTarget.value=false; completeTransitionKey.value=null; message.success(flowCompletionMessage(currentStageName.value, labels[r.data.current_stage_code] || '下一节点')); await load() } catch(e) { message.error(e.response?.data?.detail || '流转失败') } finally { submitting.value=false } }
async function rejectStage() { if (editorSaveBlocked.value) return; submitting.value=true; try { await rejectInquiryStage(props.id, { target_stage_code: rejectTarget.value, comment: rejectReason.value.trim() }); showReject.value=false; rejectReason.value=''; rejectTarget.value=null; message.success('已驳回'); await load() } catch(e) { message.error(e.response?.data?.detail || '驳回失败') } finally { submitting.value=false } }
async function changeLifecycle(action) { try { await changeOrderLifecycle(props.id,action); await load() } catch(e) { message.error(e.response?.data?.detail || '操作失败') } }
function confirmLifecycle(action) {
  const terminating = action === 'terminate'
  dialog.warning({
    title: terminating ? '确认终止订单' : '确认暂停订单',
    content: terminating
      ? '终止后订单将停止流转，只有管理员恢复后才能继续处理，确定继续吗？'
      : '暂停后订单将停止流转和相关提醒，确定继续吗？',
    positiveText: terminating ? '确认终止' : '确认暂停',
    negativeText: '取消',
    onPositiveClick: () => changeLifecycle(action),
  })
}
async function uploadFiles(e) {
  const selectedFiles = Array.from(e.target.files || [])
  e.target.value = ''
  const inspection = inspectInquiryUploadFiles(selectedFiles, files.value.length)
  if (inspection.error) {
    message.error(inspection.error)
    return
  }
  const batches = buildInquiryUploadBatches(inspection.files)
  try {
    for (const [index, batch] of batches.entries()) {
      message.info(`正在上传第${index + 1}/${batches.length}批资料`)
      const form = new FormData()
      batch.forEach(file => form.append('files', file, file.webkitRelativePath || file.name))
      await uploadInquiryFiles(props.id, form)
    }
    message.success(`已上传${inspection.files.length}个文件`)
    await load()
  } catch (err) {
    message.error(err.response?.data?.detail || '上传失败')
  }
}
async function removeFile(id) { try { await deleteInquiryFile(props.id,id); await load() } catch(e) { message.error(e.response?.data?.detail || '删除失败') } }
function confirmRemoveFile(file) {
  dialog.warning({
    title: '确认删除资料',
    content: `确定删除“${file.original_name}”吗？删除后无法恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => removeFile(file.id),
  })
}
async function downloadFile(file) {
  try {
    const response = await downloadInquiryFile(props.id, file.id)
    const url = URL.createObjectURL(response.data)
    const link = document.createElement('a')
    link.href = url
    link.download = file.original_name
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 60_000)
  } catch (error) {
    message.error(error.response?.data?.detail || '文件下载失败，请稍后重试')
  }
}
async function downloadAllFiles() {
  downloadingAll.value = true
  try {
    const response = await downloadAllInquiryFiles(props.id)
    const url = URL.createObjectURL(response.data)
    const link = document.createElement('a')
    link.href = url
    link.download = '询案_' + (order.value?.inquiry_no || props.id) + '_资料.zip'
    link.click()
    URL.revokeObjectURL(url)
  } catch (error) {
    message.error(error.response?.data?.detail || '资料打包下载失败')
  } finally {
    downloadingAll.value = false
  }
}
function editExcel(file) { editingFile.value=file; editorSaveState.value='ready'; editorSaveError.value=''; showEditor.value=true }
onMounted(() => {
  setPageHeaderAction(pageHeaderOwner, { label: '← 返回订单列表', title: '订单详情', onClick: goBack })
  void load()
})
onBeforeUnmount(() => clearPageHeaderAction(pageHeaderOwner))
</script>

<style scoped>
.order-detail{width:100%;max-width:none;margin:0;display:grid;gap:18px}.panel{background:#fff;border:1px solid #e3eaf3;border-radius:14px;padding:20px;}.detail-title-row{display:grid;gap:6px;padding:50px 0 10px}.detail-title-row h1{margin:0;color:#152642;font-size:25px}.back-link{padding:0;color:#176bd0}.detail-hero{display:grid;grid-template-columns:1fr auto;align-items:start;gap:18px;padding:28px 38px 20px}.detail-headline{display:flex;align-items:center;gap:10px}.detail-headline h2{margin:0;color:#172a46;font-size:25px}.detail-meta{margin-top:8px;color:#71819a;font-size:14px}.detail-actions{display:flex;justify-content:flex-end;gap:8px;flex-wrap:wrap}.current-status-banner{grid-column:1/-1;display:flex;align-items:center;gap:14px;padding:14px 16px;background:#effbf5;border:1px solid #b7e7ce;border-radius:8px}.current-status-banner>div{flex:1}.current-status-banner strong{color:#087c4e}.current-status-banner p{color:#4c8c70!important;margin:4px 0 0!important}.status-dot{width:9px;height:9px;border-radius:50%;background:#20a56f;box-shadow:0 0 0 5px #d8f4e5}.panel-heading,.attachment-head,.file-row{display:flex;align-items:center;justify-content:space-between;gap:16px}.attachment-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.section-kicker{color:#7c8da6;font-size:12px}.panel-heading h2{margin:4px 0 0;font-size:18px;color:#172a46}.panel-heading p{margin:5px 0 0;color:#71819a;font-size:13px}.rail-caption,.node-count{color:#71819a;font-size:13px}.rail{display:grid;grid-template-columns:repeat(6,1fr);gap:10px}.rail-step{min-height:86px;padding:15px 12px;border:1px solid #dfe7f0;border-radius:10px;background:#fbfcfe}.rail-step strong,.rail-step small{display:block}.rail-step strong{font-size:14px;color:#344765;margin:7px 0}.rail-step small{font-size:12px;color:#8694aa}.rail-index{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:50%;background:#e7edf5;color:#708098;font-size:11px}.rail-step.done{background:#f0fbf6;border-color:#ccefe0}.rail-step.done .rail-index{background:#22a874;color:white}.rail-step.current{background:#eef6ff;border:2px solid #2b84f7;padding:14px 11px}.rail-step.current .rail-index{background:#2b84f7;color:#fff}.workspace-summary{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:4px 0 16px}.workspace-summary>div{padding:13px 15px;background:#f7f9fc;border-radius:9px}.workspace-summary span,.workspace-summary strong{display:block}.workspace-summary span{font-size:12px;color:#8290a6;margin-bottom:4px}.workspace-summary strong{font-size:14px;color:#273a58}.attachment-board{border:1px solid #e2e9f2;border-radius:10px;overflow:hidden}.attachment-head{padding:13px 15px;background:#fafcff}.file-row{width:100%}.upload-trigger{color:#1677d2;cursor:pointer;font-size:13px}.upload-trigger input{display:none}.flow-actions{display:flex;gap:10px;margin-top:16px}.flow-only{display:block}.flow-only-main{width:100%}.flow-only h2,.branch-card h2{margin:4px 0 0;font-size:18px;color:#172a46}.flow-only p{margin:5px 0 0;color:#71819a;font-size:13px}.detail-grid{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(300px,.8fr);gap:18px}.node-stack{display:grid}.node{position:relative;display:grid;grid-template-columns:22px 1fr auto;align-items:center;gap:12px;min-height:67px;padding:10px 0}.node:not(:last-child){border-bottom:1px solid #edf1f6}.node-marker{width:13px;height:13px;border-radius:50%;border:3px solid #c9d5e4;background:#fff;z-index:1}.node-line{position:absolute;left:6px;top:45px;bottom:-23px;width:1px;background:#dce4ee}.node:last-child .node-line{display:none}.node strong{color:#2b3e5b;font-size:14px}.node.current{margin:0 -10px;padding:10px;border-radius:9px;background:#eef6ff}.node.current .node-marker{border-color:#2b84f7}.node.current strong{color:#176bd0}.node.done .node-marker{border-color:#23a473;background:#23a473}.node.done .node-marker:after{content:'✓';display:block;color:#fff;font-size:8px;text-align:center;line-height:7px}.side-column{display:grid;gap:18px;align-content:start}.branch-state{margin-top:14px;padding:15px;border-radius:10px;background:#f7f9fc}.branch-state span,.branch-state strong{display:block}.branch-state span{font-size:12px;color:#8090a7;margin-bottom:4px}.workspace-summary strong{font-size:14px;color:#273a58}.attachment-board{border:1px solid #e2e9f2;border-radius:10px;overflow:hidden}.attachment-head{padding:13px 15px;background:#fafcff}.file-row{width:100%}.upload-trigger{color:#1677d2;cursor:pointer;font-size:13px}.upload-trigger input{display:none}.flow-actions{display:flex;gap:10px;margin-top:16px}.flow-only{display:block}.flow-only-main{width:100%}.flow-only h2,.branch-card h2{margin:4px 0 0;font-size:18px;color:#172a46}.flow-only p{margin:5px 0 0;color:#71819a;font-size:13px}.detail-grid{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(300px,.8fr);gap:18px}.node-stack{display:grid}.node{position:relative;display:grid;grid-template-columns:22px 1fr auto;align-items:center;gap:12px;min-height:67px;padding:10px 0}.node:not(:last-child){border-bottom:1px solid #edf1f6}.node-marker{width:13px;height:13px;border-radius:50%;border:3px solid #c9d5e4;background:#fff;z-index:1}.node-line{position:absolute;left:6px;top:45px;bottom:-23px;width:1px;background:#dce4ee}.node:last-child .node-line{display:none}.node strong{color:#2b3e5b;font-size:14px}.node.current{margin:0 -10px;padding:10px;border-radius:9px;background:#eef6ff}.node.current .node-marker{border-color:#2b84f7}.node.current strong{color:#176bd0}.node.done .node-marker{border-color:#23a473;background:#23a473}.node.done .node-marker:after{content:'✓';display:block;color:#fff;font-size:8px;text-align:center;line-height:7px}.side-column{display:grid;gap:18px;align-content:start}.branch-state{margin-top:14px;padding:15px;border-radius:10px;background:#f7f9fc}.branch-state span,.branch-state strong{display:block}.branch-state span{font-size:12px;color:#8090a7}.branch-state strong{margin:5px 0;color:#203753}.history-list{display:grid;gap:13px}.history-row{display:grid;grid-template-columns:12px 1fr;gap:10px}.history-row>span{width:9px;height:9px;margin-top:5px;border-radius:50%;background:#2a83f7}.history-row strong{font-size:13px;color:#344863}.history-row p{margin:4px 0 0;color:#71819a;font-size:12px}@media(max-width:980px){.rail{grid-template-columns:repeat(3,1fr)}.detail-grid{grid-template-columns:1fr}}@media(max-width:720px){.back-link{left:16px}}@media(max-width:640px){.panel{padding:16px}.detail-hero{padding:20px 16px}.detail-hero{grid-template-columns:1fr}.rail,.workspace-summary{grid-template-columns:1fr}.detail-actions{justify-content:flex-start}.current-status-banner{align-items:flex-start}.mes-operation-heading{align-items:flex-start;flex-direction:column}}
.project-number-editor{display:flex;align-items:flex-end;justify-content:space-between;gap:18px;margin:4px 0 16px;padding:16px;background:#f7f9fc;border:1px solid #dfe8f2;border-radius:10px}.project-number-editor strong{display:block;margin-top:4px;color:#203753;font-size:15px}.project-number-editor p{margin:5px 0 0;color:#71819a;font-size:12px}.project-number-editor .n-input{width:260px}@media(max-width:640px){.project-number-editor{display:grid;align-items:stretch}.project-number-editor .n-input{width:100%}}.stage-source-badge{flex:0 0 auto;min-width:72px;width:72px;padding:4px 8px;border:1px solid #9fd9bc;border-radius:999px;background:#e2f6eb;color:#118253;text-align:center;font-size:12px;line-height:1.2}.stage-flow-track{display:grid;grid-template-columns:repeat(6,1fr);position:relative;padding:8px 10px 2px}.stage-flow-track:before{content:'';position:absolute;left:8.33%;right:8.33%;top:25px;height:3px;background:#dce5ec}.stage-flow-item{position:relative;z-index:1;display:flex;flex-direction:column;align-items:center;gap:7px;text-align:center}.stage-flow-node{display:grid;place-items:center;width:38px;height:38px;border:3px solid #dce5ec;border-radius:50%;background:#fff;color:#8291a4;font-size:13px}.stage-flow-item strong{color:#607087;font-size:13px}.stage-flow-item small{color:#8a98aa;font-size:12px}.stage-flow-item.done .stage-flow-node{border-color:#1da36f;background:#1da36f;color:#fff}.stage-flow-item.done strong{color:#118253}.stage-flow-item.current .stage-flow-node{border-color:#2b84f7;background:#2b84f7;color:#fff;box-shadow:0 0 0 5px #e2efff}.stage-flow-item.current strong{color:#176bd0}.stage-flow-item.selected .stage-flow-node{box-shadow:0 0 0 5px #e2efff}.stage-flow-item.selected strong{color:#176bd0}@media(max-width:640px){.stage-flow-track{grid-template-columns:repeat(3,1fr);row-gap:18px}.stage-flow-track:before{display:none}}
.detail-summary-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.detail-summary-grid > div { padding: 13px 15px; border-radius: 9px; background: #f7f9fc; }
.detail-summary-grid span, .detail-summary-grid strong { display: block; }
.detail-summary-grid span { margin-bottom: 4px; color: #8290a6; font-size: 12px; }
.detail-summary-grid strong { color: #273a58; font-size: 14px; }
@media (max-width: 640px) { .detail-summary-grid { grid-template-columns: 1fr 1fr; } }
 .detail-status-tags { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }
 .detail-status-tag { padding: 2px 8px; border-radius: 4px; font-size: 12px; line-height: 1.5; font-weight: 500; }
 .detail-status-tag strong { font-weight: 600; }
 .detail-status-tag.phase { color: #2563a8; background: #eef5ff; }
  .detail-status-tag.stage-node { color: #7551a1; background: #f4efff; }
 .detail-status-tag.state { color: #17845d; background: #e8f8f0; }
 .detail-hero .detail-summary-grid { grid-column: 1 / -1; margin-top: 2px; }
 .erp-sync-monitor{display:flex;align-items:center;gap:12px;margin-top:14px;padding:12px 14px;border:1px solid #cfe1f4;border-radius:10px;background:#f5faff}.erp-sync-indicator{display:grid;place-items:center;width:28px;height:28px;border-radius:50%;background:#dceeff;color:#176bd0;flex:0 0 auto}.erpSpinner{width:14px;height:14px;border:2px solid #9bc8f7;border-top-color:#176bd0;border-radius:50%;animation:erp-sync-spin 1s linear infinite}.erp-sync-dot{width:9px;height:9px;border-radius:50%;background:#2b84f7;animation:erp-sync-pulse 1.6s ease-in-out infinite}.erp-sync-copy{display:grid;gap:3px;min-width:0;flex:1}.erp-sync-copy strong{color:#1d4f87;font-size:13px}.erp-sync-copy span,.erp-sync-copy small{color:#71819a;font-size:12px}.erp-sync-countdown{color:#4b78a5;font-size:12px;white-space:nowrap}.erp-sync-monitor.is-success{border-color:#bde5d0;background:#f3fcf7}.erp-sync-monitor.is-success .erp-sync-indicator{background:#d9f4e5}.erp-sync-monitor.is-success .erp-sync-dot{background:#20a56f}.erp-sync-monitor.is-error{border-color:#f2c4c4;background:#fff7f7}.erp-sync-monitor.is-error .erp-sync-indicator{background:#fde3e3}.erp-sync-monitor.is-error .erp-sync-copy strong{color:#b23b3b}@keyframes erp-sync-spin{to{transform:rotate(360deg)}}@keyframes erp-sync-pulse{0%,100%{opacity:.45;transform:scale(.8)}50%{opacity:1;transform:scale(1.15)}}
.back-link{position:fixed;top:70px;left:262px;z-index:1000;justify-self:start;border:1px solid #b8c7d9;border-radius:999px;padding:6px 14px;color:#176bd0;background:#fff;box-shadow:0 2px 8px rgba(15,35,62,.08)}
.history-card{height:min(520px,calc(100vh - 320px));min-height:220px;overflow:hidden;display:flex;flex-direction:column}
.history-card .panel-heading{flex:0 0 auto}
.history-scroll{min-height:0;overflow-y:auto;flex:1;padding-right:4px}
.history-list{display:grid;gap:13px}
@media(max-width:980px){.history-card{height:auto;max-height:420px}}
.file-browser-toolbar{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 12px;border-bottom:1px solid #edf1f6;background:#fff}.file-breadcrumb{display:flex;align-items:center;gap:2px;flex-wrap:wrap}.file-breadcrumb .n-button{padding:0 4px}.folder-entry{cursor:pointer;background:#fcfdff}.folder-entry:hover{background:#f2f7fd}.folder-name{font-weight:600;color:#2c5d91}.folder-hint{color:#8795a8;font-size:12px}@media(max-width:640px){.file-browser-toolbar{align-items:flex-start;flex-direction:column}}
.history-title{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.history-row--reject{margin:-2px -4px;padding:12px;border:1px solid #f4bbbb;border-left:4px solid #df4b4b;border-radius:9px;background:#fff5f5}.history-row--reject>span{margin-top:5px;background:#df4b4b;box-shadow:0 0 0 4px #ffe1e1}.history-row--reject strong{color:#a52d2d}.history-reject-badge{padding:2px 7px;border-radius:999px;background:#df4b4b;color:#fff;font-size:11px;font-weight:700;line-height:1.35}.history-reject-reason{display:flex;gap:7px;margin-top:8px!important;padding:8px 10px;border-radius:6px;background:#ffe8e8;color:#9e3030!important;line-height:1.55}.history-reject-reason span{flex:0 0 auto;font-weight:700;color:#b53a3a}
.node.skipped .node-marker{border-color:#e6a23c;background:#e6a23c}.node.skipped .node-marker:after{content:'↷';display:block;color:#fff;font-size:9px;text-align:center;line-height:7px}.node.skipped strong{color:#a66b12}
.erp-order-summary{display:flex;flex-wrap:wrap;gap:4px 12px;margin-top:6px;color:#71819a;font-size:13px;line-height:1.6}.erp-order-summary span{white-space:nowrap}

.mes-node-stack{display:grid;gap:8px;margin-top:10px}.mes-node-card{margin-top:0;padding:10px 12px;border:1px solid #dce8f4;border-radius:10px;background:#f8fbff}.mes-node-summary{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px}.mes-node-summary span{display:grid;gap:2px}.mes-node-summary small{font-size:11px;color:#7f8fa5}.mes-node-summary strong{font-size:13px;color:#203a5c;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.mes-operation-stack{display:grid;gap:10px;margin-top:16px}.mes-operation-heading{display:flex;justify-content:space-between;gap:12px;align-items:center}.mes-operation-heading>span:last-child{color:#71819a;font-size:12px}.mes-node-empty{padding:8px 0;color:#8b99aa;font-size:13px}.mes-route{display:flex;gap:0;overflow-x:auto;margin-top:12px;padding:3px 0 6px}.mes-route-point{position:relative;display:flex;min-width:92px;flex:1;align-items:center;gap:5px;color:#8794a8;font-size:11px}.mes-route-point:not(:last-child)::after{content:'';height:2px;flex:1;background:#d7e0eb}.mes-route-point i{display:block;width:11px;height:11px;flex:0 0 11px;border-radius:50%;background:#c9d4e1;border:2px solid #c9d4e1}.mes-route-point.is-completed{color:#17875c}.mes-route-point.is-completed i{background:#21a875;border-color:#21a875}.mes-route-point.is-current{color:#176bd0;font-weight:600}.mes-route-point.is-current i{background:#2b84f7;border-color:#2b84f7;box-shadow:0 0 0 3px #dcecff}.mes-route-point.is-error{color:#d34d4d}.mes-route-point.is-error i{background:#e85a5a;border-color:#e85a5a}@media (max-width:800px){.mes-node-summary{grid-template-columns:repeat(2,minmax(0,1fr))}.mes-route-point{min-width:110px;flex:none}}
.history-view-panel{display:grid;gap:16px;max-height:70vh;overflow:auto;padding-right:4px}.history-view-heading{display:flex;align-items:center;justify-content:space-between;gap:12px}.history-view-heading h3{margin:4px 0 0;color:#172a46;font-size:18px}.history-view-meta{margin:0;color:#71819a;font-size:12px}.history-view-section{display:grid;gap:8px}.history-view-section h4{margin:0;color:#2b3e5b;font-size:14px}.history-view-erp-card{display:flex;flex-wrap:wrap;gap:10px 18px;padding:13px 15px;border:1px solid #dce8f4;border-radius:10px;background:#f8fbff;color:#38506d;font-size:13px}.history-view-erp-card strong{color:#176bd0}.history-file-row{display:flex;align-items:center;justify-content:space-between;gap:12px;width:100%;flex-wrap:wrap}.history-erp-table{font-size:12px}.history-file-row small{color:#8b99aa}.stage-flow-item[aria-disabled="false"],.node[aria-disabled="false"]{cursor:pointer}.stage-flow-item[aria-disabled="false"]:hover,.node[aria-disabled="false"]:hover{filter:brightness(.98)}.stage-flow-item[aria-disabled="true"],.node[aria-disabled="true"]{cursor:default}.clickable-status{cursor:pointer}.clickable-status:hover{filter:brightness(.97)}

.order-detail { gap: 14px; }
.order-detail-context { display: block; }
.detail-title-row { padding: 0 0 6px; }
.detail-hero { padding: 18px 20px 16px; }
.detail-summary-grid > div { padding: 10px 12px; }
@media (max-width: 640px) { .detail-hero { padding: 14px; } }

.detail-hero--context { border: 0; box-shadow: none; }
.order-detail { height: 100%; min-height: 0; }
.order-detail-spin { display: block; height: 100%; min-height: 0; }
.order-detail-spin :deep(.n-spin-content) { height: 100%; min-height: 0; }
.history-view-erp-details{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px 12px;padding:12px 14px;border:1px solid #e4ebf4;border-radius:10px;background:#fff}.history-view-erp-details>div{display:grid;gap:3px;min-width:0}.history-view-erp-details span{color:#8290a6;font-size:11px}.history-view-erp-details strong{overflow-wrap:anywhere;color:#2b3e5b;font-size:12px}@media(max-width:720px){.history-view-erp-details{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>

<template>
  <section class="workflow-config-page">
    <header class="page-heading">
      <div>
        <h1>流程版本配置</h1>
        <p>一次发布更新整套固定节点规则；在途订单继续沿用其创建时绑定的版本。</p>
      </div>
      <n-space>
        <n-button :loading="loading" @click="loadPage">重新加载</n-button>
        <n-button type="primary" :loading="saving" :disabled="!draft" @click="saveDraft">保存草稿</n-button>
        <n-button type="success" :loading="publishing" :disabled="!draft" @click="publishDraft">发布全局版本</n-button>
      </n-space>
    </header>

    <n-alert type="warning" :show-icon="true" class="wecom-pending-alert">
      企业微信提醒尚未真实接入：节点提醒当前只写入系统通知队列（可在后台审计查询），不会推送到企微；正式接入由后台配置完成后启用。
    </n-alert>

    <n-alert v-if="errorMessage" type="error" closable @close="errorMessage = ''">
      {{ errorMessage }}
    </n-alert>

    <n-alert v-for="warning in draftWarnings" :key="warning" type="info" :show-icon="true">
      {{ warning }}
    </n-alert>

    <n-card class="version-card" :bordered="false">
      <div class="version-summary">
        <div>
          <span class="summary-label">当前草稿</span>
          <strong>{{ draft ? `V${draft.version_no}` : '加载中' }}</strong>
          <n-tag v-if="draft" size="small" :type="draft.status === 'draft' ? 'warning' : 'success'">
            {{ draft.status === 'draft' ? '草稿' : '已发布' }}
          </n-tag>
        </div>
        <div>
          <span class="summary-label">当前已发布版本</span>
          <strong>{{ publishedVersion ? `V${publishedVersion.version_no}` : '暂无' }}</strong>
          <span class="muted">新建订单将使用该版本</span>
        </div>
        <div>
          <span class="summary-label">固定节点</span>
          <strong>{{ rules.length }} 个</strong>
          <span class="muted">仅可配置，不能增删或排序</span>
        </div>
      </div>
    </n-card>

    <section class="editor-grid">
      <n-card title="固定节点目录" class="catalog-card" :bordered="false">
        <n-spin :show="loading">
          <n-menu v-model:value="selectedStageCode" :options="menuOptions" />
        </n-spin>
      </n-card>

      <n-card class="rule-card" :bordered="false">
        <template #header>
          <div class="rule-title">
            <div>
              <span class="stage-parent">{{ currentParentLabel }}</span>
              <strong>{{ currentRule?.stage_name || currentRule?.stage_label || currentRule?.stage_code || '请选择节点' }}</strong>
            </div>
            <n-tag v-if="currentRule" :type="currentRule.enabled ? 'success' : 'default'" size="small">
              {{ currentRule.enabled ? '已启用' : '已停用' }}
            </n-tag>
          </div>
        </template>

        <n-empty v-if="!currentRule && !loading" description="暂无可编辑的节点规则" />
        <n-form v-else-if="currentRule" label-placement="top" class="rule-form">
          <section class="form-section">
            <div class="section-heading"><strong>节点处理</strong><span>定义此节点是否参与流转及由谁处理。</span></div>
            <n-grid :cols="2" :x-gap="18" :y-gap="4" responsive="screen" item-responsive>
              <n-form-item-gi span="1 s:2">
                <template #label>启用节点</template>
                <n-switch v-model:value="currentRule.enabled">
                  <template #checked>启用</template><template #unchecked>停用</template>
                </n-switch>
              </n-form-item-gi>
              <n-form-item-gi span="1 s:2">
                <template #label>完成方式</template>
                <n-checkbox-group v-model:value="currentRule.completion_modes">
                  <n-space>
                    <n-checkbox value="manual">人工确认</n-checkbox>
                    <n-checkbox value="erp" :disabled="true">ERP 同步 <n-tag size="small" type="warning" :bordered="false">待接入</n-tag></n-checkbox>
                    <n-checkbox value="automatic">系统自动</n-checkbox>
                  </n-space>
                </n-checkbox-group>
              </n-form-item-gi>
              <n-form-item-gi span="1 s:2" label="处理人">
                <n-select v-model:value="currentRule.assignee_user_ids" multiple filterable :options="userOptions" placeholder="选择已启用的系统用户" />
              </n-form-item-gi>
              <n-form-item-gi span="1 s:2" label="文件权限">
                <n-radio-group v-model:value="currentRule.file_policy">
                  <n-space>
                    <n-radio value="none">不提供资料入口</n-radio>
                    <n-radio value="view">仅查看</n-radio>
                    <n-radio value="upload">允许上传</n-radio>
                    <n-radio value="edit">上传和在线编辑</n-radio>
                  </n-space>
                </n-radio-group>
              </n-form-item-gi>
              <n-form-item-gi span="1 s:2">
                <n-checkbox v-model:checked="currentRule.requires_project_no">完成前必须填写立项号</n-checkbox>
              </n-form-item-gi>
            </n-grid>
          </section>

          <section class="form-section">
            <div class="section-heading"><strong>流转范围</strong><span>由管理员为本节点配置可完成、驳回和特殊操作的目标范围。</span></div>
            <n-form-item label="完成后可跳转至">
              <n-select v-model:value="currentRule.complete_target_stage_codes" multiple filterable :options="targetOptions" placeholder="选择完成后的可达节点" />
            </n-form-item>
            <n-form-item label="可驳回至">
              <n-select v-model:value="currentRule.reject_target_stage_codes" multiple filterable :options="targetOptions" placeholder="选择可驳回节点；订单操作时仍须填写理由" />
            </n-form-item>
            <n-form-item label="特殊操作目标（如无需运算）">
              <n-select v-model:value="currentRule.special_target_stage_codes.skip" multiple filterable :options="targetOptions" placeholder="未配置时不提供特殊跳转" />
            </n-form-item>
          </section>

          <section class="form-section no-border">
            <div class="section-heading"><strong>提醒对象</strong><span>具体时限和频率请在“时限与提醒”中单独调整。</span></div>
            <n-checkbox-group v-model:value="currentRule.reminder_recipients">
              <n-space>
                <n-checkbox value="assignee">处理人</n-checkbox>
                <n-checkbox value="creator">发起人</n-checkbox>
                <n-checkbox value="admin">管理员</n-checkbox>
              </n-space>
            </n-checkbox-group>
          </section>
        </n-form>
      </n-card>
    </section>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import {
  NAlert, NButton, NCard, NCheckbox, NCheckboxGroup, NEmpty, NForm, NFormItem, NFormItemGi,
  NGrid, NMenu, NRadio, NRadioGroup, NSelect, NSpace, NSpin, NSwitch, NTag, useMessage,
} from 'naive-ui'
import { getAdminUsers, getWorkflowDraft, getWorkflowVersions, publishWorkflowDraft, replaceWorkflowDraftRules } from '../api/config'

const message = useMessage()
const loading = ref(false)
const saving = ref(false)
const publishing = ref(false)
const errorMessage = ref('')
const draft = ref(null)
const draftWarnings = computed(() => draft.value?.warnings || [])
const versions = ref([])
const users = ref([])
const selectedStageCode = ref(null)

const parentLabels = {
  1: '寻案阶段',
  2: '立项开发阶段',
  3: 'PMC 阶段',
  4: '生产阶段',
  5: '出货阶段',
  6: '结案完成阶段',
}

const rules = computed(() => draft.value?.rules || [])
const currentRule = computed(() => rules.value.find(rule => rule.stage_code === selectedStageCode.value) || null)
const currentParentLabel = computed(() => parentLabels[currentRule.value?.parent_node_id] || '节点规则')
const publishedVersion = computed(() => versions.value.find(version => version.status === 'published') || null)
const userOptions = computed(() => users.value
  .filter(user => user.is_active !== false)
  .map(user => ({ label: user.display_name || user.wecom_userid || `用户 ${user.id}`, value: user.id })))
const targetOptions = computed(() => rules.value
  .filter(rule => rule.enabled && rule.stage_code !== currentRule.value?.stage_code)
  .map(rule => ({ label: rule.stage_name || rule.stage_label || rule.stage_code, value: rule.stage_code })))
const menuOptions = computed(() => {
  const groups = new Map()
  rules.value.forEach(rule => {
    const parentId = rule.parent_node_id || 0
    if (!groups.has(parentId)) groups.set(parentId, [])
    groups.get(parentId).push({ label: rule.stage_name || rule.stage_label || rule.stage_code, key: rule.stage_code })
  })
  return [...groups.entries()].sort(([left], [right]) => left - right).map(([parentId, children]) => ({
    type: 'group', label: parentLabels[parentId] || '未分组节点', key: `group-${parentId}`, children,
  }))
})

function normalizeRule(rule) {
  return {
    ...rule,
    enabled: rule.enabled !== false,
    completion_modes: [...(rule.completion_modes || [])],
    file_policy: rule.file_policy || 'none',
    requires_project_no: Boolean(rule.requires_project_no),
    assignee_user_ids: [...(rule.assignee_user_ids || [])],
    complete_target_stage_codes: [...(rule.complete_target_stage_codes || rule.complete_targets || [])],
    reject_target_stage_codes: [...(rule.reject_target_stage_codes || rule.reject_targets || [])],
    special_target_stage_codes: { ...(rule.special_target_stage_codes || rule.special_targets || {}), skip: [...((rule.special_target_stage_codes || rule.special_targets || {}).skip || [])] },
    reminder_recipients: [...(rule.reminder_recipients || [])],
  }
}

function draftPayload() {
  return rules.value.map(rule => ({
    stage_code: rule.stage_code,
    enabled: rule.enabled,
    completion_modes: rule.completion_modes,
    file_policy: rule.file_policy,
    requires_project_no: rule.requires_project_no,
    assignee_user_ids: rule.assignee_user_ids,
    complete_target_stage_codes: rule.complete_target_stage_codes,
    reject_target_stage_codes: rule.reject_target_stage_codes,
    special_target_stage_codes: rule.special_target_stage_codes,
    reminder_recipients: rule.reminder_recipients,
  }))
}

function errorDetail(error, fallback) {
  return error.response?.data?.detail || fallback
}

async function loadPage() {
  loading.value = true
  errorMessage.value = ''
  try {
    const [draftResponse, versionsResponse, usersResponse] = await Promise.all([
      getWorkflowDraft(), getWorkflowVersions(), getAdminUsers(),
    ])
    draft.value = { ...draftResponse.data, rules: (draftResponse.data.rules || []).map(normalizeRule) }
    versions.value = versionsResponse.data || []
    users.value = usersResponse.data || []
    selectedStageCode.value = selectedStageCode.value && rules.value.some(rule => rule.stage_code === selectedStageCode.value)
      ? selectedStageCode.value
      : rules.value[0]?.stage_code || null
  } catch (error) {
    errorMessage.value = errorDetail(error, '流程规则加载失败，请稍后重试。')
  } finally {
    loading.value = false
  }
}

async function saveDraft({ quiet = false } = {}) {
  saving.value = true
  errorMessage.value = ''
  try {
    const response = await replaceWorkflowDraftRules(draftPayload())
    if (response.data?.rules) draft.value = { ...response.data, rules: response.data.rules.map(normalizeRule) }
    if (!quiet) message.success('全局草稿已保存')
    return true
  } catch (error) {
    errorMessage.value = errorDetail(error, '草稿保存失败。')
    return false
  } finally {
    saving.value = false
  }
}

async function publishDraft() {
  if (!(await saveDraft({ quiet: true }))) return
  publishing.value = true
  errorMessage.value = ''
  try {
    await publishWorkflowDraft()
    message.success('流程全局版本已发布；仅新建订单使用新版本')
    await loadPage()
  } catch (error) {
    errorMessage.value = errorDetail(error, '发布失败，请根据校验提示完善全部节点规则。')
  } finally {
    publishing.value = false
  }
}

onMounted(loadPage)
</script>

<style scoped>
.workflow-config-page { display: grid; gap: 18px; color: #182334; }
.page-heading, .version-summary, .rule-title, .section-heading { display: flex; align-items: center; }
.page-heading { justify-content: space-between; gap: 20px; }
.page-heading h1 { margin: 0; font-size: 28px; }
.page-heading p, .muted, .section-heading span, .stage-parent { color: #6b7c95; font-size: 13px; }
.page-heading p { margin: 8px 0 0; }
:deep(.version-card), :deep(.catalog-card), :deep(.rule-card) { border: 1px solid #e3eaf2; border-radius: 14px; box-shadow: 0 10px 28px rgba(36, 61, 88, .06); }
.version-summary { gap: 0; }
.version-summary > div { display: grid; gap: 6px; min-width: 210px; padding: 4px 28px; border-right: 1px solid #edf1f5; }
.version-summary > div:first-child { padding-left: 4px; }
.version-summary > div:last-child { border-right: 0; }
.summary-label { color: #6b7c95; font-size: 12px; }
.version-summary strong { font-size: 20px; }
.editor-grid { display: grid; grid-template-columns: minmax(250px, .7fr) minmax(0, 1.75fr); gap: 18px; align-items: start; }
.catalog-card { position: sticky; top: 12px; }
.rule-title { justify-content: space-between; gap: 16px; }
.rule-title > div { display: grid; gap: 5px; }
.rule-title strong { font-size: 18px; }
.rule-form { display: grid; gap: 8px; }
.form-section { padding: 4px 0 22px; border-bottom: 1px solid #edf1f5; }
.form-section.no-border { border-bottom: 0; padding-bottom: 0; }
.section-heading { justify-content: space-between; gap: 16px; margin-bottom: 12px; }
.section-heading strong { font-size: 15px; }
@media (max-width: 900px) { .editor-grid { grid-template-columns: 1fr; } .catalog-card { position: static; } }
@media (max-width: 680px) { .page-heading, .version-summary { align-items: flex-start; flex-direction: column; } .version-summary > div { width: 100%; padding: 12px 0; border-right: 0; border-bottom: 1px solid #edf1f5; } }
</style>

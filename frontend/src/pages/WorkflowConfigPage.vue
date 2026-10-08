<template>
  <section class="workflow-config-page">
    <PageScrollFrame>
    <template #fixed>
    <PageContext class="compact-page-context">

    <header class="page-heading">
      <div>
        <h1>流程节点配置</h1>
        <p>配置按节点单独保存，保存后立即对尚未流转到该节点的订单生效。</p>
      </div>
      <n-button :loading="loading" @click="runWithPreservedScroll(loadPage)">重新加载</n-button>
    </header>
    </PageContext>
    </template>

    <n-alert v-if="errorMessage" type="error" closable @close="errorMessage = ''">
      {{ errorMessage }}
    </n-alert>
    <n-alert type="info" :show-icon="true">
      ERP 状态已接入系统，配置中不显示占位提示；“允许在线编辑”只能编辑已有文件，不能上传新文件。
    </n-alert>

    <n-alert v-if="currentRuleGap" type="warning" :show-icon="true">
      节点 {{ currentRuleGap.stage_name }} 的原处理人已离职，当前没有有效处理人。完成人员交接前，新订单不能进入该节点。
    </n-alert>

    <section class="editor-grid">
      <n-card title="固定节点目录" class="catalog-card" :bordered="false">
        <n-spin :show="loading">
          <n-collapse v-model:expanded-names="expandedPhases">
            <n-collapse-item v-for="phase in phases" :key="phase.id" :name="phase.id">
              <template #header>
                <span class="phase-title">{{ phase.label }}</span>
              </template>
              <div class="node-list">
                <button
                  v-for="rule in phase.rules"
                  :key="rule.stage_code"
                  class="node-button"
                  :class="{ selected: selectedStageCode === rule.stage_code }"
                  type="button"
                  @click="selectRule(rule.stage_code)"
                >
                  <span>{{ rule.stage_name }}</span>
                  <n-tag size="small" :type="rule.enabled ? 'success' : 'default'">
                    {{ rule.enabled ? '启用' : '停用' }}
                  </n-tag>
                </button>
              </div>
            </n-collapse-item>
          </n-collapse>
        </n-spin>
      </n-card>

      <n-card class="rule-card" :bordered="false">
        <template #header>
          <div class="rule-title">
            <div>
              <span class="stage-parent">{{ currentPhaseLabel }}</span>
              <strong>{{ currentRule?.stage_name || '请选择节点' }}</strong>
            </div>
            <div v-if="currentRule" class="rule-header-actions">
              <div class="rule-header-status">
                <n-tag :type="currentRule.enabled ? 'success' : 'default'">
                  {{ currentRule.enabled ? '已启用' : '已停用' }}
                </n-tag>
                <small>修改人：{{ currentRule.updated_by_name || '系统初始化' }} · 修改时间：{{ formatTime(currentRule.updated_at) }}</small>
              </div>
              <n-button type="primary" :loading="saving" @click="saveCurrentRule">保存当前节点</n-button>
            </div>
          </div>
        </template>

        <n-empty v-if="!currentRule && !loading" description="请选择左侧节点进行配置" />
        <n-form v-else-if="currentRule" label-placement="top" class="rule-form">
          <section class="form-section">
            <div class="section-heading"><strong>节点处理</strong><span>定义节点是否启用以及完成方式。</span></div>
            <n-grid :cols="2" :x-gap="18" :y-gap="4" responsive="screen" item-responsive>
              <n-form-item-gi span="1 s:2" label="启用节点">
                <n-switch v-model:value="currentRule.enabled">
                  <template #checked>启用</template><template #unchecked>停用</template>
                </n-switch>
              </n-form-item-gi>
              <n-form-item-gi span="1 s:2" label="完成方式">
                <n-checkbox-group v-model:value="currentRule.completion_modes">
                  <n-space>
                    <n-checkbox value="manual">人工确认</n-checkbox>
                    <n-checkbox value="erp">ERP 同步</n-checkbox>
                    <n-checkbox value="mes">MES 同步确认</n-checkbox>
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
                    <n-radio value="edit_existing">允许在线编辑</n-radio>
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
            <div class="section-heading"><strong>流转范围</strong><span>未配置驳回目标时，系统默认返回前一个节点；已手工配置的目标会保留。</span></div>
            <n-form-item label="完成后可流转至">
              <n-select v-model:value="currentRule.complete_target_stage_codes" multiple filterable :options="targetOptions" />
            </n-form-item>
            <n-form-item label="可驳回至">
              <n-select v-model:value="currentRule.reject_target_stage_codes" multiple filterable :options="targetOptions" />
            </n-form-item>
            <n-form-item label="特殊操作目标">
              <n-select v-model:value="currentRule.special_target_stage_codes.skip" multiple filterable :options="targetOptions" />
            </n-form-item>
          </section>

        </n-form>
      </n-card>
    </section>
  </PageScrollFrame>
  </section>
</template>

<script setup>
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { computed, onMounted, ref } from 'vue'
import {
  NAlert, NButton, NCard, NCheckbox, NCheckboxGroup, NCollapse, NCollapseItem, NEmpty,
  NForm, NFormItem, NFormItemGi, NGrid, NRadio, NRadioGroup, NSelect, NSpace, NSpin,
  NSwitch, NTag, useMessage,
} from 'naive-ui'
import { getAdminUsers, getStageConfigs, getWeComHandoverGaps, updateStageConfig } from '../api/config'
import { formatDateTime } from '../utils/time'
import { runWithPreservedScroll } from '../utils/scroll-position'

const message = useMessage()
const loading = ref(false)
const saving = ref(false)
const errorMessage = ref('')
const rules = ref([])
const users = ref([])
const selectedStageCode = ref(null)
const expandedPhases = ref([])
const handoverGaps = ref([])

const phaseLabels = { 1: '询案阶段', 2: '立项开发阶段', 3: 'PMC 阶段', 4: '生产阶段', 5: '出货阶段', 6: '结案完成阶段' }
const phases = computed(() => {
  const groups = new Map()
  rules.value.forEach(rule => {
    const id = rule.parent_node_id || 0
    if (!groups.has(id)) groups.set(id, [])
    groups.get(id).push(rule)
  })
  return [...groups.entries()].sort(([left], [right]) => left - right).map(([id, items]) => ({ id, label: phaseLabels[id] || '其他阶段', rules: items }))
})
const currentRule = computed(() => rules.value.find(rule => rule.stage_code === selectedStageCode.value) || null)
const currentPhaseLabel = computed(() => phaseLabels[currentRule.value?.parent_node_id] || '节点规则')
const currentRuleGap = computed(() => handoverGaps.value.find(gap => gap.stage_code === currentRule.value?.stage_code) || null)
const userOptions = computed(() => users.value.filter(user => user.is_active !== false && user.wecom_status !== 0).map(user => ({ label: user.display_name || user.wecom_userid || `用户 ${user.id}`, value: user.id })))
const targetOptions = computed(() => rules.value.filter(rule => rule.enabled && rule.stage_code !== currentRule.value?.stage_code).map(rule => ({ label: rule.stage_name, value: rule.stage_code })))

function normalizeRule(rule) {
  return {
    ...rule,
    file_policy: rule.file_policy === 'view' ? 'edit_existing' : rule.file_policy,
    completion_modes: [...(rule.completion_modes || [])],
    assignee_user_ids: [...(rule.assignee_user_ids || [])],
    complete_target_stage_codes: [...(rule.complete_target_stage_codes || [])],
    reject_target_stage_codes: [...(rule.reject_target_stage_codes || [])],
    special_target_stage_codes: { ...(rule.special_target_stage_codes || {}), skip: [...(rule.special_target_stage_codes?.skip || [])] },
  }
}

function formatTime(value) {
  return formatDateTime(value)
}

function selectRule(stageCode) {
  selectedStageCode.value = stageCode
}

function errorDetail(error, fallback) {
  return error.response?.data?.detail || fallback
}

async function loadPage() {
  loading.value = true
  errorMessage.value = ''
  try {
    const [configResponse, usersResponse, gapResponse] = await Promise.all([getStageConfigs(), getAdminUsers(), getWeComHandoverGaps()])
    rules.value = (configResponse.data || []).map(normalizeRule)
    users.value = usersResponse.data || []
    handoverGaps.value = gapResponse.data || []
    if (!rules.value.some(rule => rule.stage_code === selectedStageCode.value)) selectedStageCode.value = null
  } catch (error) {
    errorMessage.value = errorDetail(error, '流程节点配置加载失败，请稍后重试。')
  } finally {
    loading.value = false
  }
}

async function saveCurrentRule() {
  if (!currentRule.value) return
  saving.value = true
  errorMessage.value = ''
  try {
    const response = await updateStageConfig(currentRule.value.stage_code, {
      stage_code: currentRule.value.stage_code,
      enabled: currentRule.value.enabled,
      completion_modes: currentRule.value.completion_modes,
      file_policy: currentRule.value.file_policy,
      requires_project_no: currentRule.value.requires_project_no,
      assignee_user_ids: currentRule.value.assignee_user_ids,
      complete_target_stage_codes: currentRule.value.complete_target_stage_codes,
      reject_target_stage_codes: currentRule.value.reject_target_stage_codes,
      special_target_stage_codes: currentRule.value.special_target_stage_codes,
    })
    const index = rules.value.findIndex(rule => rule.stage_code === currentRule.value.stage_code)
    if (index >= 0) rules.value[index] = normalizeRule(response.data)
    message.success('当前节点配置已保存并立即生效')
  } catch (error) {
    errorMessage.value = errorDetail(error, '节点配置保存失败，请检查配置后重试。')
  } finally {
    saving.value = false
  }
}

onMounted(loadPage)
</script>

<style scoped>
.workflow-config-page { display: grid; gap: 18px; color: #182334; }
.page-heading, .rule-title, .section-heading { display: flex; align-items: center; }
.page-heading { justify-content: space-between; gap: 20px; }
.page-heading h1 { margin: 0; font-size: 28px; }
.page-heading p, .section-heading span, .stage-parent { color: #6b7c95; font-size: 13px; }
.page-heading p { margin: 8px 0 0; }
:deep(.catalog-card), :deep(.rule-card) { border: 1px solid #e3eaf2; border-radius: 14px;  }
.editor-grid { display: grid; grid-template-columns: minmax(250px, .7fr) minmax(0, 1.75fr); gap: 18px; align-items: start; }
.catalog-card { position: sticky; top: 12px; }
.phase-title { font-weight: 600; }
.node-list { display: grid; gap: 6px; padding: 2px 0 8px; }
.node-button { display: flex; justify-content: space-between; align-items: center; width: 100%; padding: 10px 12px; border: 0; border-radius: 7px; background: transparent; color: #243b5a; cursor: pointer; text-align: left; }
.node-button:hover, .node-button.selected { background: #e7f5ef; color: #079455; }
.rule-title { justify-content: space-between; gap: 16px; }
.rule-title > div:first-child { display: grid; gap: 5px; }
.rule-title strong { font-size: 18px; }
.rule-header-actions { display: flex; align-items: center; gap: 16px; }
.rule-header-status { display: grid; justify-items: end; gap: 5px; }
.rule-header-status small { color: #8290a4; font-size: 12px; font-weight: 400; white-space: nowrap; }
.rule-form { display: grid; gap: 8px; }
.form-section { padding: 4px 0 22px; border-bottom: 1px solid #edf1f5; }
.form-section.no-border { border-bottom: 0; padding-bottom: 0; }
.section-heading { justify-content: space-between; gap: 16px; margin-bottom: 12px; }
.section-heading strong { font-size: 15px; }
@media (max-width: 900px) { .editor-grid { grid-template-columns: 1fr; } .catalog-card { position: static; } }
@media (max-width: 640px) { .rule-title, .rule-header-actions { align-items: flex-start; flex-direction: column; } .rule-header-status { justify-items: start; } .rule-header-status small { white-space: normal; } }
</style>

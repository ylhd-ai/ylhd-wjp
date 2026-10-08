<template>
  <section class="mes-config-page">
    <PageScrollFrame>
    <template #fixed>
    <PageContext class="compact-page-context">

    <header class="page-heading">
      <div>
        <h1>MES 配置状态</h1>
        <p>开发者管理员可调整 MES 只读同步开关和周期；访问地址与凭据由环境变量提供。</p>
      </div>
      <n-button :loading="loading" @click="runWithPreservedScroll(loadConfig)">重新加载</n-button>
    </header>
    </PageContext>
    </template>

    <n-alert v-if="messageText" :type="messageType" :show-icon="true">{{ messageText }}</n-alert>
    <n-alert type="info" :show-icon="true">{{ config?.hint || 'MES 运行配置保存后由后台调度器读取。' }}</n-alert>

    <n-card v-if="config" class="config-card" :bordered="false">
      <n-form label-placement="top" :model="form">
        <div class="config-grid">
          <div class="config-item config-item-wide">
            <div>
              <p class="item-label">MES 产品制造数据同步</p>
              <p class="item-hint">只读同步 MES 工单、工艺路线和工序进度</p>
            </div>
            <n-switch v-model:value="form.mes_enabled" />
          </div>
          <n-form-item label="MES 同步周期（分钟）">
            <n-input-number v-model:value="form.mes_sync_interval_minutes" :min="1" :max="1440" />
          </n-form-item>
        </div>
        <div class="form-actions">
          <n-button :loading="saving" type="primary" @click="saveConfig">保存配置</n-button>
          <n-button :disabled="saving" @click="resetDefaults">恢复默认值</n-button>
        </div>
      </n-form>
    </n-card>

    <n-card v-if="config" class="config-card" :bordered="false">
      <div class="connection-row">
        <div>
          <p class="item-label">MES 连接状态</p>
          <p class="item-hint">{{ config.mes_base_url || '未配置 MES 服务地址' }}</p>
        </div>
        <n-tag :type="config.mes_configured ? 'success' : 'warning'" round>
          {{ config.mes_configured ? '已配置' : '未配置' }}
        </n-tag>
      </div>
    </n-card>
  </PageScrollFrame>
  </section>
</template>

<script setup>
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { onMounted, ref } from 'vue'
import { NAlert, NButton, NCard, NForm, NFormItem, NInputNumber, NSwitch, NTag, useMessage } from 'naive-ui'
import { getDeveloperMesConfig, updateDeveloperMesConfig } from '../api/developer'
import { runWithPreservedScroll } from '../utils/scroll-position'

const message = useMessage()
const config = ref(null)
const loading = ref(false)
const saving = ref(false)
const messageText = ref('')
const messageType = ref('success')
const form = ref({
  mes_enabled: false,
  mes_sync_interval_minutes: 5,
})

function copyToForm(value) {
  form.value = {
    mes_enabled: value.mes_enabled ?? false,
    mes_sync_interval_minutes: value.mes_sync_interval_minutes ?? 5,
  }
}

async function loadConfig() {
  loading.value = true
  messageText.value = ''
  try {
    config.value = (await getDeveloperMesConfig()).data
    copyToForm(config.value)
  } catch (error) {
    messageType.value = 'error'
    messageText.value = error.response?.data?.detail || '加载 MES 配置失败'
  } finally {
    loading.value = false
  }
}

async function saveConfig() {
  saving.value = true
  messageText.value = ''
  try {
    config.value = (await updateDeveloperMesConfig(form.value)).data
    copyToForm(config.value)
    messageType.value = 'success'
    messageText.value = 'MES 同步配置已保存，后台调度器将按新配置运行。'
    message.success(messageText.value)
  } catch (error) {
    messageType.value = 'error'
    messageText.value = error.response?.data?.detail || '保存 MES 配置失败'
  } finally {
    saving.value = false
  }
}

function resetDefaults() {
  form.value = {
    mes_enabled: false,
    mes_sync_interval_minutes: 5,
  }
}

onMounted(loadConfig)
</script>

<style scoped>
.mes-config-page{display:grid;gap:14px}
.page-heading{display:flex;justify-content:space-between;align-items:flex-start;gap:16px}
.page-heading h1{margin:0;color:#172a46;font-size:20px}
.page-heading p{margin:5px 0 0;color:#71819a;font-size:13px}
.config-card{border-radius:12px}
.config-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.config-item{background:var(--color-background-secondary,#f4f6fa);border-radius:8px;padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:12px}
.config-item-wide{grid-column:1 / -1}
.item-label{margin:0;font-size:13px;color:#172a46}
.item-hint{margin:3px 0 0;font-size:12px;color:#8a98aa}
.form-actions{display:flex;gap:10px;margin-top:8px}
.connection-row{display:flex;justify-content:space-between;align-items:center;gap:12px}
@media(max-width:640px){.config-grid{grid-template-columns:1fr}.config-item-wide{grid-column:auto}.page-heading{display:block}.page-heading .n-button{margin-top:12px}}
</style>

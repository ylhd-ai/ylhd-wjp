<template>
  <section class="wecom-integration-page">
    <header class="page-heading">
      <div>
        <h1>企微接入</h1>
        <p>本阶段仅核对接入前置条件；授权、通讯录和消息功能均待后续接入。</p>
      </div>
      <n-tag type="warning" size="large">{{ stateLabel }}</n-tag>
    </header>

    <n-alert v-if="errorMessage" type="error" closable @close="errorMessage = ''">{{ errorMessage }}</n-alert>

    <section class="status-grid">
      <n-card title="接入状态" :bordered="false" class="status-card">
        <n-spin :show="loading">
          <n-result status="info" title="待接入" description="当前系统仍使用本地账号；管理员完成名单启用和角色分配后，才能进入后续接入阶段。">
            <template #footer><n-button @click="loadStatus">刷新状态</n-button></template>
          </n-result>
        </n-spin>
      </n-card>

      <n-card title="回调前置条件" :bordered="false" class="status-card">
        <n-list bordered>
          <n-list-item>
            <n-thing title="可信域名"><template #description>必须使用企业主体可验证的域名。</template><template #header-extra><n-tag :type="status.trusted_domain_required ? 'warning' : 'success'">{{ status.trusted_domain_required ? '需配置' : '已满足' }}</n-tag></template></n-thing>
          </n-list-item>
          <n-list-item>
            <n-thing title="HTTPS"><template #description>回调入口必须由 HTTPS 对外提供服务。</template><template #header-extra><n-tag :type="status.https_required ? 'warning' : 'success'">{{ status.https_required ? '需配置' : '已满足' }}</n-tag></template></n-thing>
          </n-list-item>
          <n-list-item>
            <n-thing title="回调路径"><template #description><code>{{ status.callback_path || '/api/auth/wecom/callback' }}</code></template><template #header-extra><n-tag type="default">待启用</n-tag></template></n-thing>
          </n-list-item>
        </n-list>
      </n-card>
    </section>

    <n-card title="管理员后续操作" :bordered="false" class="guide-card">
      <n-steps vertical :current="1" status="process">
        <n-step title="准备可信域名与 HTTPS">将反向代理和证书部署完成，再登记回调地址。</n-step>
        <n-step title="导入后启用人员">后续名单进入系统后，仍须由管理员手动启用并分配角色。</n-step>
        <n-step title="启用授权与提醒">待接入需求单独实施并完成安全校验后开放。</n-step>
      </n-steps>
    </n-card>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { NAlert, NButton, NCard, NList, NListItem, NResult, NSpin, NSteps, NStep, NTag, NThing } from 'naive-ui'
import { getWeComIntegrationStatus } from '../api/config'

const loading = ref(false)
const errorMessage = ref('')
const status = reactive({ integration_state: 'pending', trusted_domain_required: true, https_required: true, callback_path: '/api/auth/wecom/callback' })
const stateLabel = computed(() => status.integration_state === 'pending' ? '待接入' : status.integration_state)

async function loadStatus() {
  loading.value = true
  errorMessage.value = ''
  try {
    Object.assign(status, (await getWeComIntegrationStatus()).data)
  } catch (error) {
    errorMessage.value = error.response?.data?.detail || '接入状态加载失败。'
  } finally {
    loading.value = false
  }
}

onMounted(loadStatus)
</script>

<style scoped>
.wecom-integration-page { display: grid; gap: 18px; color: #182334; }
.page-heading { display: flex; align-items: center; justify-content: space-between; gap: 18px; }
.page-heading h1 { margin: 0; font-size: 28px; }
.page-heading p { margin: 8px 0 0; color: #6b7c95; font-size: 13px; }
.status-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
:deep(.status-card), :deep(.guide-card) { border: 1px solid #e3eaf2; border-radius: 14px; box-shadow: 0 10px 28px rgba(36, 61, 88, .06); }
code { padding: 2px 6px; border-radius: 4px; color: #155d63; background: #edf5f5; }
@media (max-width: 780px) { .status-grid { grid-template-columns: 1fr; } .page-heading { align-items: flex-start; flex-direction: column; } }
</style>

<template>
  <section class="system-status-page">
    <PageScrollFrame>
    <template #fixed>
    <PageContext class="compact-page-context">

    <header class="page-heading">
      <div>
        <h1>企业微信通讯录状态</h1>
        <p>查看企微事件接收、数据核对和人员交接情况。</p>
      </div>
      <n-button :loading="loading" type="primary" @click="runWithPreservedScroll(loadStatus)">刷新状态</n-button>
    </header>
    </PageContext>
    </template>
    <n-alert v-if="errorMessage" type="error">{{ errorMessage }}</n-alert>
    <section class="metric-grid">
      <n-card v-for="metric in metrics" :key="metric.label" :bordered="false" class="metric-card">
        <span>{{ metric.label }}</span><strong>{{ metric.value }}</strong><small>{{ metric.note }}</small>
      </n-card>
    </section>
    <n-card :bordered="false" class="status-card">
      <template #header>
        <div><strong>连接与同步状态</strong><p>自建应用通过 HTTPS 回调接收通讯录变更事件。</p></div>
      </template>
      <n-descriptions bordered :column="1">
        <n-descriptions-item label="应用凭证">
          <n-tag :type="configured ? 'success' : 'warning'">{{ configured ? '已配置' : '待配置' }}</n-tag>
        </n-descriptions-item>
        <n-descriptions-item label="接收事件服务器">
          <n-tag :type="status?.callback_configured ? 'success' : 'warning'">{{ status?.callback_configured ? '正常' : '待配置' }}</n-tag>
          <span class="status-note">回调地址：{{ status?.callback_path || '/api/wecom/callback' }}</span>
        </n-descriptions-item>
        <n-descriptions-item label="实时事件处理">
          <n-tag :type="status?.failed_events ? 'error' : 'success'">{{ status?.failed_events ? `${status.failed_events} 个失败` : '正常' }}</n-tag>
          <span class="status-note">最后接收：{{ formatTime(status?.last_event_at) }}</span>
        </n-descriptions-item>
        <n-descriptions-item label="定时一致性核对">
          <n-tag type="success">已启用</n-tag>
          <span class="status-note">最后核对：{{ formatTime(status?.last_full_sync_at) }}</span>
        </n-descriptions-item>
      </n-descriptions>
    </n-card>
  </PageScrollFrame>
  </section>
</template>

<script setup>
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { computed, onMounted, ref } from 'vue'
import { NAlert, NButton, NCard, NDescriptions, NDescriptionsItem, NTag } from 'naive-ui'
import { getWeComStatus } from '../api/developer'
import { runWithPreservedScroll } from '../utils/scroll-position'

const loading = ref(false)
const errorMessage = ref('')
const status = ref(null)
const configured = computed(() => status.value?.integration_state === 'configured')
const metrics = computed(() => [
  { label: '待处理事件', value: status.value?.pending_events ?? 0, note: '事件队列' },
  { label: '失败事件', value: status.value?.failed_events ?? 0, note: '近 24 小时' },
  { label: '待人员交接', value: status.value?.pending_handovers ?? 0, note: '需业务管理员处理' },
  { label: '最后全量核对', value: formatTime(status.value?.last_full_sync_at), note: '通讯录状态' },
])
function formatTime(value) { return value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '暂无记录' }
async function loadStatus() {
  loading.value = true
  errorMessage.value = ''
  try { status.value = (await getWeComStatus()).data }
  catch (error) { errorMessage.value = error.response?.data?.detail || '企微状态获取失败' }
  finally { loading.value = false }
}
onMounted(loadStatus)
</script>

<style scoped>
.system-status-page { display: grid; gap: 18px; color: #182334; }
.page-heading { display: flex; justify-content: space-between; align-items: flex-start; gap: 18px; }
.page-heading h1 { margin: 0; font-size: 28px; }
.page-heading p { margin: 8px 0 0; color: #6b7c95; font-size: 13px; }
.metric-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
:deep(.metric-card), :deep(.status-card) { border: 1px solid #e3eaf2; border-radius: 14px;  }
.metric-card { display: grid; gap: 7px; }
.metric-card span, .metric-card small, .status-card p, .status-note { color: #6b7c95; font-size: 12px; }
.metric-card strong { font-size: 24px; }
.status-card p { margin: 4px 0 0; font-weight: 400; }
.status-note { margin-left: 12px; }
@media (max-width: 800px) { .metric-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 560px) { .page-heading { flex-direction: column; } .metric-grid { grid-template-columns: 1fr; } }
</style>

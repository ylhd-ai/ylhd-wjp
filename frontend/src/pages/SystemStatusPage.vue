<template>
  <section class="system-status-page">
    <header class="page-heading">
      <div>
        <h1>系统状态</h1>
        <p>仅供开发者管理员查看运行状态，不包含业务数据。</p>
      </div>
      <n-button :loading="loading" @click="loadHealth">刷新状态</n-button>
    </header>
    <n-alert v-if="errorMessage" type="error">{{ errorMessage }}</n-alert>
    <n-card :bordered="false" class="status-card">
      <n-descriptions bordered :column="1">
        <n-descriptions-item label="接口状态">
          <n-tag :type="health?.status === 'ok' ? 'success' : 'warning'">{{ health?.status === 'ok' ? '正常' : '未知' }}</n-tag>
        </n-descriptions-item>
        <n-descriptions-item label="服务说明">业务数据、订单金额和客户信息不在开发者工作区展示。</n-descriptions-item>
      </n-descriptions>
    </n-card>
  </section>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { NAlert, NButton, NCard, NDescriptions, NDescriptionsItem, NTag } from 'naive-ui'
import { getSystemHealth } from '../api/developer'

const health = ref(null)
const loading = ref(false)
const errorMessage = ref('')
async function loadHealth() {
  loading.value = true
  errorMessage.value = ''
  try { health.value = (await getSystemHealth()).data }
  catch (error) { errorMessage.value = error.response?.data?.detail || '系统状态获取失败' }
  finally { loading.value = false }
}
onMounted(loadHealth)
</script>

<style scoped>
.system-status-page { display: grid; gap: 18px; color: #182334; }
.page-heading { display: flex; justify-content: space-between; align-items: flex-start; gap: 18px; }
.page-heading h1 { margin: 0; font-size: 28px; }
.page-heading p { margin: 8px 0 0; color: #6b7c95; font-size: 13px; }
.status-card { border: 1px solid #e3eaf2; border-radius: 14px; max-width: 760px; }
</style>
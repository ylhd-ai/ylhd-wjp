<template>
  <section class="erp-config-page">
    <header class="page-heading">
      <div>
        <h1>ERP 接入配置</h1>
        <p>金蝶连接参数由部署环境变量注入，此处不显示账号密码；修改配置后需重启 backend 容器生效。</p>
      </div>
      <n-button :loading="loading" @click="loadConfig">重新加载</n-button>
    </header>

    <n-alert type="warning" :show-icon="true">
      {{ config?.hint || '配置由环境变量提供。' }}
    </n-alert>

    <n-card v-if="config" class="config-card" :bordered="false">
      <div class="config-grid">
        <div class="config-item">
          <div>
            <p class="item-label">ERP 集成总开关</p>
            <p class="item-hint">关闭时不启动任何金蝶同步</p>
          </div>
          <n-tag :type="config.erp_enabled ? 'success' : 'default'" round>
            {{ config.erp_enabled ? '已启用' : '未启用' }}
          </n-tag>
        </div>
        <div class="config-item">
          <div>
            <p class="item-label">定时刷新</p>
            <p class="item-hint">由总开关与刷新间隔共同控制</p>
          </div>
          <n-tag :type="config.erp_enabled ? 'success' : 'warning'" round>
            {{ config.erp_enabled ? '开启' : '待接入' }}
          </n-tag>
        </div>
        <div class="config-item">
          <div>
            <p class="item-label">订单状态刷新间隔</p>
            <p class="item-hint">检查金蝶审批状态变化的频率</p>
          </div>
          <strong class="item-value">{{ config.status_sync_interval_minutes }} 分钟</strong>
        </div>
        <div class="config-item">
          <div>
            <p class="item-label">物料详情刷新间隔</p>
            <p class="item-hint">采购/委外/自制单数量与状态刷新</p>
          </div>
          <strong class="item-value">{{ config.material_sync_interval_minutes }} 分钟</strong>
        </div>
        <div class="config-item">
          <div>
            <p class="item-label">物料扫描周期</p>
            <p class="item-hint">后台扫描到期任务的间隔</p>
          </div>
          <strong class="item-value">{{ config.material_sync_scan_seconds }} 秒</strong>
        </div>
        <div class="config-item">
          <div>
            <p class="item-label">金蝶连接状态</p>
            <p class="item-hint">{{ config.kingdee_base_url || '未配置金蝶服务地址' }}</p>
          </div>
          <n-tag :type="config.kingdee_configured ? 'success' : 'warning'" round>
            {{ config.kingdee_configured ? '已配置' : '未配置' }}
          </n-tag>
        </div>
      </div>
    </n-card>
  </section>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { NAlert, NButton, NCard, NTag, useMessage } from 'naive-ui'
import { getDeveloperErpConfig as getErpConfig } from '../api/developer'

const message = useMessage()
const config = ref(null)
const loading = ref(false)

async function loadConfig() {
  loading.value = true
  try {
    config.value = (await getErpConfig()).data
  } catch (e) {
    message.error(e.response?.data?.detail || '加载 ERP 配置失败')
  } finally {
    loading.value = false
  }
}
onMounted(loadConfig)
</script>

<style scoped>
.erp-config-page{display:grid;gap:14px}
.page-heading{display:flex;justify-content:space-between;align-items:flex-start;gap:16px}
.page-heading h1{margin:0;color:#172a46;font-size:20px}
.page-heading p{margin:5px 0 0;color:#71819a;font-size:13px}
.config-card{border-radius:12px}
.config-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.config-item{background:var(--color-background-secondary,#f4f6fa);border-radius:8px;padding:12px 14px;display:flex;justify-content:space-between;align-items:center;gap:12px}
.item-label{margin:0;font-size:13px;color:#172a46}
.item-hint{margin:3px 0 0;font-size:12px;color:#8a98aa}
.item-value{font-size:15px;color:#172a46}
@media(max-width:640px){.config-grid{grid-template-columns:1fr}}
</style>

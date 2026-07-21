<template>
  <n-grid cols="4" x-gap="12">
    <n-grid-item><n-card><n-statistic label="今日新增" :value="data.today_new" /></n-card></n-grid-item>
    <n-grid-item><n-card><n-statistic label="待审批" :value="data.pending_approval" /></n-card></n-grid-item>
    <n-grid-item><n-card><n-statistic label="进行中" :value="data.in_progress" /></n-card></n-grid-item>
    <n-grid-item><n-card><n-statistic label="本月完成" :value="data.month_completed" /></n-card></n-grid-item>
  </n-grid>
</template>
<script setup>
defineProps({ data: Object })
</script>

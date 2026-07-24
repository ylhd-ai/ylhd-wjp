<template>
  <n-grid cols="5" x-gap="12" responsive="screen" item-responsive>
    <n-grid-item span="5 m:1 l:1">
      <n-card class="stat-card">
        <n-space align="center" justify="space-between">
          <n-space vertical :size="2">
            <n-text depth="3" class="stat-label">今日新增</n-text>
            <n-text class="stat-value">{{ data.today_new }}</n-text>
            <n-text v-if="deltaText('today_new')" depth="3" class="stat-delta"
              :type="deltaType('today_new')">{{ deltaText('today_new') }}</n-text>
          </n-space>
          <TrendChart v-if="trend" :data="trend.today_new" color="#18a058" />
        </n-space>
      </n-card>
    </n-grid-item>
    <n-grid-item span="5 m:1 l:1">
      <n-card class="stat-card">
        <n-space align="center" justify="space-between">
          <n-space vertical :size="2">
            <n-text depth="3" class="stat-label">进行中</n-text>
            <n-text class="stat-value">{{ data.in_progress }}</n-text>
            <n-text v-if="deltaText('in_progress')" depth="3" class="stat-delta"
              :type="deltaType('in_progress')">{{ deltaText('in_progress') }}</n-text>
          </n-space>
          <TrendChart v-if="trend" :data="trend.in_progress" color="#2080f0" />
        </n-space>
      </n-card>
    </n-grid-item>
    <n-grid-item span="5 m:1 l:1">
      <n-card class="stat-card">
        <n-space align="center" justify="space-between">
          <n-space vertical :size="2">
            <n-text depth="3" class="stat-label">异常订单</n-text>
            <n-text class="stat-value">{{ data.abnormal }}</n-text>
            <n-text v-if="deltaText('abnormal')" depth="3" class="stat-delta"
              :type="deltaType('abnormal')">{{ deltaText('abnormal') }}</n-text>
          </n-space>
          <TrendChart v-if="trend" :data="trend.abnormal" color="#d03050" />
        </n-space>
      </n-card>
    </n-grid-item>
    <n-grid-item span="5 m:1 l:1">
      <n-card class="stat-card">
        <n-space align="center" justify="space-between">
          <n-space vertical :size="2">
            <n-text depth="3" class="stat-label">本周完成</n-text>
            <n-text class="stat-value">{{ data.week_completed }}</n-text>
            <n-text v-if="deltaText('week_completed')" depth="3" class="stat-delta"
              :type="deltaType('week_completed')">{{ deltaText('week_completed') }}</n-text>
          </n-space>
          <TrendChart v-if="trend" :data="trend.week_completed" color="#f0a020" />
        </n-space>
      </n-card>
    </n-grid-item>
    <n-grid-item span="5 m:1 l:1">
      <n-card class="stat-card">
        <n-space align="center" justify="space-between">
          <n-space vertical :size="2">
            <n-text depth="3" class="stat-label">本月完成</n-text>
            <n-text class="stat-value">{{ data.month_completed }}</n-text>
            <n-text v-if="deltaText('month_completed')" depth="3" class="stat-delta"
              :type="deltaType('month_completed')">{{ deltaText('month_completed') }}</n-text>
          </n-space>
          <TrendChart v-if="trend" :data="trend.month_completed" color="#7c3aed" />
        </n-space>
      </n-card>
    </n-grid-item>
  </n-grid>
</template>

<script setup>
import { h, onMounted, onUnmounted } from 'vue'
import { NGrid, NGridItem, NCard, NText, NSpace } from 'naive-ui'
import * as echarts from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

echarts.use([LineChart, GridComponent, CanvasRenderer])

const props = defineProps({
  data: { type: Object, required: true },
  trend: { type: Object, default: null },
})

function deltaText(key) {
  if (!props.trend || !Array.isArray(props.trend[key]) || props.trend[key].length < 2) return ''
  const arr = props.trend[key]
  const delta = arr[arr.length - 1] - arr[arr.length - 2]
  if (delta > 0) return '\u8f83\u6628\u65e5 +' + delta
  if (delta < 0) return '\u8f83\u6628\u65e5 ' + delta
  return '\u4e0e\u6628\u65e5\u6301\u5e73'
}

function deltaType(key) {
  if (!props.trend || !Array.isArray(props.trend[key]) || props.trend[key].length < 2) return 'default'
  const delta = props.trend[key].at(-1) - props.trend[key].at(-2)
  if (delta > 0) return 'success'
  if (delta < 0) return 'warning'
  return 'default'
}

const TrendChart = {
  props: { data: Array, color: String },
  setup(props) {
    let chart = null
    const containerRef = { value: null }

    onMounted(mountChart)
    onUnmounted(() => { if (chart) chart.dispose() })

    function mountChart() {
      if (!containerRef.value) return
      chart = echarts.init(containerRef.value, null, { width: 80, height: 32 })
      chart.setOption({
        grid: { top: 1, right: 0, bottom: 1, left: 0 },
        xAxis: { show: false, data: Array.from({ length: props.data.length }, (_, i) => i) },
        yAxis: { show: false },
        series: [{
          type: 'line',
          data: props.data,
          smooth: true,
          symbol: 'none',
          lineStyle: { color: props.color, width: 2 },
          areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: props.color + '40' },
            { offset: 1, color: props.color + '05' },
          ]) },
        }],
      })
    }

    return () => h('div', { ref: containerRef, style: { width: '80px', height: '32px' } })
  },
}
</script>

<style scoped>
.stat-card { border-radius: 6px; }
.stat-label { font-size: 13px; }
.stat-value { font-size: 28px; font-weight: 700; line-height: 1.2; }
.stat-delta { font-size: 12px; }
</style>

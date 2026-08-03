<template>
  <n-grid cols="1 s:2 m:3 l:5" responsive="screen" item-responsive x-gap="12" y-gap="12" class="stats-grid">
    <n-grid-item v-for="card in cards" :key="card.key" span="1">
      <n-card
        :class="['stat-card', { 'stat-card-clickable': isViewer && card.filterKey }]"
        @click="onCardClick(card)"
      >
        <div class="stat-card__top">
          <n-text depth="3" class="stat-label">{{ card.label }}</n-text>
          <span class="stat-mark" :style="{ background: card.color }"></span>
        </div>
        <n-text class="stat-value">{{ formatValue(card) }}</n-text>
        <n-text v-if="deltaText(card.key)" depth="3" class="stat-delta" :type="deltaType(card.key)">
          {{ deltaText(card.key) }}
        </n-text>
        <n-text v-else depth="3" class="stat-hint">{{ card.hint }}</n-text>
      </n-card>
    </n-grid-item>
  </n-grid>
</template>

<script setup>
import { computed } from 'vue'
import { NGrid, NGridItem, NCard, NText } from 'naive-ui'
import { useUserStore } from '../stores/user'

const props = defineProps({
  data: { type: Object, required: true },
  trend: { type: Object, default: null },
})

const emit = defineEmits(['card-click'])
const store = useUserStore()
const isViewer = computed(() => store.role === 'viewer')

const cards = [
  { key: 'today_new', label: '今日新增', hint: '订单录入', color: '#159a68', filterKey: 'today_new' },
  { key: 'in_progress', label: '进行中', hint: '未完成订单', color: '#2563eb', filterKey: 'in_progress' },
  { key: 'pending_approval', label: '待审批', hint: '等待当前级别处理', color: '#d97706', filterKey: 'pending_approval' },
  { key: 'abnormal', label: '异常 / 逾期', hint: '驳回订单', color: '#dc4b4b', filterKey: 'abnormal' },
  { key: 'month_amount', label: '本月完成金额', hint: '已完成订单金额', color: '#0f766e', filterKey: 'month_completed', currency: true },
]

function formatValue(card) {
  const value = props.data[card.key] ?? 0
  return card.currency ? '¥' + Number(value).toLocaleString() : value
}

function onCardClick(card) {
  if (isViewer.value && card.filterKey) emit('card-click', card.filterKey)
}

function deltaText(key) {
  if (!props.trend || !Array.isArray(props.trend[key]) || props.trend[key].length < 2) return ''
  const arr = props.trend[key]
  const delta = arr[arr.length - 1] - arr[arr.length - 2]
  if (delta > 0) return '较昨日 +' + delta
  if (delta < 0) return '较昨日 ' + delta
  return '与昨日持平'
}

function deltaType(key) {
  if (!props.trend || !Array.isArray(props.trend[key]) || props.trend[key].length < 2) return 'default'
  const delta = props.trend[key].at(-1) - props.trend[key].at(-2)
  return delta > 0 ? 'success' : delta < 0 ? 'warning' : 'default'
}
</script>

<style scoped>
.stat-card { border-radius: 6px; min-height: 112px; }
.stat-card-clickable { cursor: pointer; transition: box-shadow 0.2s ease, transform 0.2s ease; }
.stat-card-clickable:hover { box-shadow: 0 8px 18px rgba(31, 41, 55, 0.1); transform: translateY(-2px); }
.stat-card__top { display: flex; align-items: center; justify-content: space-between; }
.stat-mark { width: 8px; height: 8px; border-radius: 50%; }
.stat-label { font-size: 13px; }
.stat-value { display: block; margin-top: 14px; font-size: 27px; font-weight: 750; line-height: 1.1; }
.stat-delta, .stat-hint { display: block; margin-top: 9px; font-size: 12px; }
</style>

<template>
  <section class="approval-levels">
    <div class="levels-heading">{{ nodeName ? `${nodeName} · 多级审批明细` : '多级审批明细' }}</div>
    <div v-if="loading" class="empty-levels">正在加载审批明细…</div>
    <div v-else>
      <div v-if="!rounds.length" class="empty-levels">当前节点暂无审批级别</div>
      <section v-for="round in rounds" :key="round.round_number" class="approval-round">
        <button
          class="round-toggle"
          type="button"
          :data-round="round.round_number"
          :aria-expanded="isRoundExpanded(round.round_number)"
          @click="toggleRound(round.round_number)"
        >
          <span>第 {{ round.round_number }} 轮审批</span>
          <span class="round-time">{{ round.started_at ? formatTime(round.started_at) : '' }}</span>
          <span>{{ isRoundExpanded(round.round_number) ? '收起 ↑' : '展开 ↓' }}</span>
        </button>
        <div v-if="isRoundExpanded(round.round_number)" class="level-list round-content">
          <article v-for="level in round.levels" :key="level.id" class="level-row">
            <div class="level-heading">
              <span class="level-order">L{{ level.level_order }}</span>
              <strong>{{ level.name }}</strong>
              <span class="level-mode">{{ level.approval_mode === 'parallel' ? '并行审批' : '顺序审批' }}</span>
              <span class="level-state" :class="level.status">{{ stateLabel(level.status) }}</span>
            </div>
            <div class="level-meta">
              审批人：{{ level.approvers?.map(item => item.name).join('、') || '未配置' }}
              <span v-if="level.approval_mode === 'parallel'"> · 通过 {{ level.approved_count }}/{{ level.required_count }}</span>
            </div>
            <div v-if="level.records?.length" class="level-records">
              <div v-for="record in level.records" :key="record.id">
                {{ record.user_name }} · {{ record.action === 'approve' ? '通过' : '驳回' }}<span v-if="record.comment"> · {{ record.comment }}</span><span v-if="record.created_at"> · {{ formatTime(record.created_at) }}</span>
              </div>
            </div>
          </article>
        </div>
      </section>
    </div>
  </section>
</template>

<script setup>
import { ref, watch } from 'vue'
import { formatDateTime } from '../utils/time'

const props = defineProps({
  nodeName: { type: String, default: '' },
  rounds: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
})
const expandedRound = ref(null)

watch(() => props.rounds, (rounds) => {
  expandedRound.value = rounds.length ? rounds[rounds.length - 1].round_number : null
}, { immediate: true })

function isRoundExpanded(roundNumber) {
  return expandedRound.value === roundNumber
}

function toggleRound(roundNumber) {
  expandedRound.value = isRoundExpanded(roundNumber) ? null : roundNumber
}

function formatTime(value) {
  return formatDateTime(value)
}

function stateLabel(status) {
  return { completed: '已完成', approved: '已完成', in_progress: '审批中', rejected: '已驳回', pending: '待处理' }[status] || status
}
</script>

<style scoped>
.approval-levels { border-top: 1px solid #e4e7ec; border-bottom: 1px solid #e4e7ec; }
.levels-heading { min-height: 44px; padding: 0 4px; display: flex; align-items: center; color: #2d3440; font-weight: 600; }
.approval-round { border-top: 1px solid #e4e7ec; }
.round-toggle { width: 100%; min-height: 44px; border: 0; background: #fff; padding: 0 8px; display: flex; align-items: center; gap: 10px; color: #2d3440; cursor: pointer; font: inherit; font-weight: 600; text-align: left; }
.round-toggle > :last-child { margin-left: auto; color: #66707e; font-size: 12px; font-weight: 400; }
.round-time { color: #7e8794; font-size: 12px; font-weight: 400; }
.level-list { padding: 0 0 12px; display: grid; gap: 8px; }
.level-row { border-left: 3px solid #aab2bd; background: #f7f8fa; padding: 10px 12px; }
.level-heading { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.level-order { color: #2869c7; font-weight: 700; }
.level-mode, .level-state { color: #66707e; font-size: 12px; }
.level-state.in_progress { color: #2869c7; }
.level-state.completed, .level-state.approved { color: #26905c; }
.level-state.rejected { color: #c43d3d; }
.level-meta, .level-records { margin-top: 6px; color: #66707e; font-size: 12px; line-height: 1.7; }
.empty-levels { color: #7e8794; padding: 8px 4px; }
</style>

<template>
  <section class="approval-levels">
    <button class="levels-toggle" type="button" @click="expanded = !expanded" :aria-expanded="expanded">
      <span>多级审批明细</span>
      <span>{{ expanded ? '收起' : '展开' }} {{ expanded ? '↑' : '↓' }}</span>
    </button>
    <div v-if="expanded" class="level-list">
      <div v-if="!levels.length" class="empty-levels">当前节点暂无审批级别</div>
      <article v-for="level in levels" :key="level.id" class="level-row">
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
            {{ record.user_name }} · {{ record.action === 'approve' ? '通过' : '驳回' }}<span v-if="record.comment"> · {{ record.comment }}</span>
          </div>
        </div>
      </article>
    </div>
  </section>
</template>

<script setup>
import { ref } from 'vue'
defineProps({ levels: { type: Array, default: () => [] } })
const expanded = ref(false)
function stateLabel(status) {
  return { completed: '已完成', approved: '已完成', in_progress: '审批中', rejected: '已驳回', pending: '待处理' }[status] || status
}
</script>

<style scoped>
.approval-levels { border-top: 1px solid #e4e7ec; border-bottom: 1px solid #e4e7ec; }
.levels-toggle { width: 100%; min-height: 44px; border: 0; background: transparent; padding: 0 4px; display: flex; align-items: center; justify-content: space-between; color: #2d3440; cursor: pointer; font: inherit; font-weight: 600; }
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
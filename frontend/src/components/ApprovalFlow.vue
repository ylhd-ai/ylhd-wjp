<template>
  <div class="approval-flow" aria-label="订单审批流程">
    <template v-for="(node, index) in nodes" :key="node.node_id">
      <button
        class="flow-node"
        :class="[node.status, { selected: node.node_id === selectedNodeId }]"
        type="button"
        :data-node-id="node.node_id"
        :disabled="!node.can_view_detail"
        :title="node.can_view_detail ? `查看${node.name}审批明细` : (node.detail_denied_reason || '无权查看该节点审批明细')"
        @click="selectNode(node)"
      >
        <span class="node-index">{{ node.node_id }}</span>
        <span class="node-name">{{ node.name }}</span>
        <span class="node-status">{{ node.status === 'skipped' ? '已跳过' : (statusLabels[node.status] || node.status) }}</span>
      </button>
      <span v-if="index < nodes.length - 1" class="flow-arrow" aria-hidden="true">→</span>
    </template>
  </div>
</template>

<script setup>
const props = defineProps({
  nodes: { type: Array, default: () => [] },
  selectedNodeId: { type: [Number, String], default: null },
})
const emit = defineEmits(['node-select'])
const statusLabels = { completed: '已完成', current: '进行中', pending: '待处理', rejected: '已驳回' }

function selectNode(node) {
  if (node.can_view_detail) emit('node-select', node)
}
</script>

<style scoped>
.approval-flow { display: flex; align-items: stretch; gap: 8px; width: 100%; overflow-x: auto; padding: 4px 0 10px; }
.flow-node { flex: 1 0 112px; min-height: 72px; border: 1px solid #d8dee8; border-radius: 6px; background: #f7f8fa; padding: 10px; display: grid; grid-template-columns: 24px 1fr; align-content: center; gap: 2px 8px; font: inherit; text-align: left; cursor: pointer; }
.flow-node:disabled { cursor: not-allowed; opacity: .72; }
.flow-node.selected { box-shadow: 0 0 0 2px #2563eb; }
.node-index { grid-row: 1 / 3; align-self: center; width: 24px; height: 24px; border-radius: 50%; background: #9098a5; color: #fff; text-align: center; line-height: 24px; font-weight: 600; }
.node-name { color: #2d3440; font-weight: 600; white-space: nowrap; }
.node-status { color: #747d8b; font-size: 12px; }
.flow-node.completed { border-color: #63b287; background: #f0f9f4; }
.flow-node.completed .node-index { background: #26905c; }
.flow-node.current { border-color: #3b78d8; background: #eef5ff; box-shadow: inset 0 0 0 1px #3b78d8; }
.flow-node.current .node-index { background: #2869c7; }
.flow-node.rejected { border-color: #d75b5b; background: #fff2f2; }
.flow-node.rejected .node-index { background: #c43d3d; }
.flow-node.skipped { border-color: #aab2bd; border-style: dashed; background: #f1f3f5; }
.flow-node.skipped .node-index { background: #7e8794; }
.flow-arrow { flex: 0 0 20px; align-self: center; color: #7e8794; font-size: 22px; text-align: center; }
@media (max-width: 760px) {
  .approval-flow { flex-direction: column; overflow: visible; }
  .flow-node { flex-basis: auto; width: 100%; box-sizing: border-box; }
  .flow-arrow { transform: rotate(90deg); height: 20px; line-height: 20px; }
}
</style>

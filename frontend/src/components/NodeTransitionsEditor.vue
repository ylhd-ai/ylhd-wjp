<template>
  <n-card title="节点跳转规则">
    <n-form-item label="选择节点">
      <n-select v-model:value="selectedNode" :options="nodeOptions" @update:value="loadRules" />
    </n-form-item>
    <n-checkbox-group v-model:value="checkedTargets">
      <n-space vertical>
        <n-checkbox v-for="n in targetOptions" :key="n.value" :value="n.value" :label="n.label" />
      </n-space>
    </n-checkbox-group>
    <n-button type="primary" @click="saveRules" style="margin-top:12px">保存此节点跳转规则</n-button>
  </n-card>
</template>
<script setup>
import { ref, computed } from 'vue'
import { NCard, NFormItem, NSelect, NCheckboxGroup, NCheckbox, NSpace, NButton, useMessage } from 'naive-ui'
const props = defineProps({ nodes: Array, transitions: Array })
const emit = defineEmits(['save'])
const message = useMessage()
const selectedNode = ref(1)
const checkedTargets = ref([])
const nodeOptions = computed(() => props.nodes.map(n => ({ label: n.label, value: n.id })))
const targetOptions = computed(() => props.nodes.filter(n => n.id !== selectedNode.value).map(n => ({ label: n.label, value: n.id })))
function loadRules() {
  checkedTargets.value = (props.transitions || []).filter(t => t.from_node === selectedNode.value).map(t => t.to_node)
}
function saveRules() {
  emit('save', { from_node: selectedNode.value, targets: checkedTargets.value })
  message.success('已保存')
}
</script>

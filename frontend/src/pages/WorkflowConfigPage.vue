<template>
  <n-space vertical size="large">
    <NodeTransitionsEditor :nodes="nodes" :transitions="transitions" @save="saveTransitions" />
    <n-card title="褰撳墠瑙勫垯鎬昏锛堢煩闃佃鍥撅級">
      <n-table :columns="matrixCols" :data="matrixData" :bordered="true" size="small" />
    </n-card>
    <n-card title="鑺傜偣瀹℃壒浜哄垎閰?>
      <n-table :columns="approverCols" :data="approvers" :bordered="true" size="small" />
    </n-card>
  </n-space>
</template>
<script setup>
import { ref, computed, onMounted } from 'vue'
import { NSpace, NCard, NTable, useMessage } from 'naive-ui'
import NodeTransitionsEditor from '../components/NodeTransitionsEditor.vue'
import api from '../api/index'
const message = useMessage()
const nodes = ref([{ id: 1, label: '璁㈠崟褰曞叆涓庡垵瀹? }, { id: 2, label: '鎶€鏈瘎瀹?宸ヨ壓璁捐' }, { id: 3, label: '鐢熶骇鎺掓湡' }, { id: 4, label: '鐢熶骇鎵ц' }, { id: 5, label: '璐ㄦ楠屾敹' }, { id: 6, label: '灏炬缁撴竻' }])
const transitions = ref([]); const approvers = ref([])
const matrixCols = computed(() => [{ title: '', key: 'label', width: 120 }, ...nodes.value.map(n => ({ title: String(n.id), key: `n${n.id}`, width: 50 }))])
const matrixData = computed(() => nodes.value.map(n => {
  const row = { label: n.label }
  nodes.value.forEach(t => { row[`n${t.id}`] = '' })
  transitions.value.filter(tr => tr.from_node === n.id).forEach(tr => { row[`n${tr.to_node}`] = 'X' })
  return row
}))
const approverCols = [{ title: '鑺傜偣', key: 'node_label', width: 160 }, { title: '瀹℃壒浜?, key: 'approvers', width: 200 }, { title: '妯″紡', key: 'mode', width: 100 }]
async function load() {
  try { const [t, a] = await Promise.all([api.get('/config/transitions'), api.get('/config/approvers')]); transitions.value = t.data; approvers.value = a.data } catch {}
}
async function saveTransitions(data) {
  try { await api.put('/config/transitions', data); message.success('宸蹭繚瀛?); await load() } catch (e) { message.error('淇濆瓨澶辫触') }
}
onMounted(load)
</script>

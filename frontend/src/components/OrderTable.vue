<template>
  <n-data-table :columns="columns" :data="data" :pagination="pagination" :loading="loading" :row-key="(r) => r.id"
    @update:page="(p) => $emit('pageChange', p)" @update:page-size="(s) => $emit('pageSizeChange', s)" />
</template>
<script setup>
import { NDataTable } from 'naive-ui'
defineProps({ columns: Array, data: Array, pagination: [Object, Boolean], loading: Boolean })
defineEmits(['pageChange', 'pageSizeChange'])
</script>

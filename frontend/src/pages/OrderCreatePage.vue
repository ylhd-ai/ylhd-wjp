<template>
  <main class="order-create-page">
    <PageScrollFrame>
    <template #fixed>
    <PageContext class="compact-page-context">
      <header class="page-heading"><div><h1>询案发起</h1></div></header>
    </PageContext>
    </template>
    <n-card class="page-card order-create">
    <n-form ref="formRef" :model="form" :rules="rules" label-placement="left" label-width="90">
      <n-form-item label="客户名称" path="customer_name">
        <n-input v-model:value="form.customer_name" maxlength="128" placeholder="" />
      </n-form-item>
      <n-form-item label="询案号" path="inquiry_no">
        <n-input v-model:value="form.inquiry_no" maxlength="64" placeholder="" />
      </n-form-item>
      <n-form-item label="客户等级" path="customer_level">
        <n-input v-model:value="form.customer_level" maxlength="64" placeholder="" />
      </n-form-item>
      <n-form-item label="数量" path="quantity">
        <n-input v-model:value="form.quantity" type="number" min="0" placeholder="" />
      </n-form-item>
      <n-form-item label="附件" path="files">
        <n-upload v-model:file-list="fileList" multiple :default-upload="false" :max="10" accept=".xls,.xlsx,.pdf,.docx,.png,.jpg,.jpeg,.zip">
          <n-button>选择附件</n-button>
        </n-upload>
      </n-form-item>
      <n-space justify="center">
        <n-button @click="router.push('/orders')">取消</n-button>
        <n-button type="primary" :loading="submitting" @click="submit">发起询案</n-button>
      </n-space>
    </n-form>
  </n-card>
  </PageScrollFrame>
  </main>
</template>

<script setup>
import PageContext from '../components/PageContext.vue'
import PageScrollFrame from '../components/PageScrollFrame.vue'
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { NCard, NForm, NFormItem, NInput, NUpload, NSpace, NButton, useMessage } from 'naive-ui'
import { createInquiry } from '../api/orders'
import { orderDetailLocation } from '../utils/order-navigation'

const router = useRouter()
const message = useMessage()
const formRef = ref(null)
const submitting = ref(false)
const fileList = ref([])
const form = reactive({ customer_name: '', customer_level: '', inquiry_no: '', quantity: '' })
const rules = {
  customer_name: [{ required: true, message: '请输入客户名称', trigger: ['input', 'blur'] }],
  inquiry_no: [{ required: true, message: '请输入询案号', trigger: ['input', 'blur'] }],
}

async function submit() {
  try { await formRef.value?.validate() } catch { return }
  if (!fileList.value.length) { message.error('请至少上传一个附件'); return }
  submitting.value = true
  try {
    const data = new FormData()
    data.append('customer_name', form.customer_name)
    if (form.customer_level.trim()) data.append('customer_level', form.customer_level.trim())
    data.append('inquiry_no', form.inquiry_no)
    if (form.quantity !== '') data.append('quantity', form.quantity)
    fileList.value.forEach(item => { if (item.file) data.append('files', item.file) })
    const response = await createInquiry(data)
    message.success('询案已发起')
    router.push(orderDetailLocation(response.data.id, '/orders'))
  } catch (error) {
    message.error(error.response?.data?.detail || '询案发起失败')
  } finally { submitting.value = false }
}
</script>

<style scoped>
.order-create { width: min(100%, 760px); margin: 0 auto; }
.order-create-page { display: grid; gap: 10px; }
.page-heading h1 { margin: 0; color: #18263a; font-size: 25px; }
</style>

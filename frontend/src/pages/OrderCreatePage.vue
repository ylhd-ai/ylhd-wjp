<template>
  <n-card title="订单录入" class="page-card order-create">
    <n-form ref="formRef" :model="form" :rules="rules" label-placement="left" label-width="90">
      <n-form-item label="客户名称" path="customer_name">
        <n-input v-model:value="form.customer_name" maxlength="128" placeholder="请输入客户名称" />
      </n-form-item>
      <n-form-item label="产品描述" path="product_desc">
        <n-input v-model:value="form.product_desc" type="textarea" :autosize="{ minRows: 3, maxRows: 6 }" placeholder="请输入产品或需求说明" />
      </n-form-item>
      <n-form-item label="订单金额" path="amount">
        <n-input-number v-model:value="form.amount" :min="0" :precision="2" style="width:100%" />
      </n-form-item>
      <n-form-item label="交付日期" path="delivery_date">
        <n-date-picker v-model:value="deliveryTimestamp" type="date" clearable style="width:100%" />
      </n-form-item>
      <n-space justify="end">
        <n-button @click="router.push('/orders')">取消</n-button>
        <n-button type="primary" :loading="submitting" @click="submit">提交初审</n-button>
      </n-space>
    </n-form>
  </n-card>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { NCard, NForm, NFormItem, NInput, NInputNumber, NDatePicker, NSpace, NButton, useMessage } from 'naive-ui'
import { createOrder } from '../api/orders'
import { orderDetailLocation } from '../utils/order-navigation'

const router = useRouter()
const message = useMessage()
const formRef = ref(null)
const submitting = ref(false)
const deliveryTimestamp = ref(null)
const form = reactive({ customer_name: '', product_desc: '', amount: 0 })
const rules = { customer_name: [{ required: true, message: '请输入客户名称', trigger: ['input', 'blur'] }] }

async function submit() {
  try { await formRef.value?.validate() } catch { return }
  submitting.value = true
  try {
    const response = await createOrder({
      ...form,
      delivery_date: deliveryTimestamp.value ? new Date(deliveryTimestamp.value).toISOString() : null,
    })
    message.success('订单已提交初审')
    router.push(orderDetailLocation(response.data.id, '/orders'))
  } catch (error) {
    message.error(error.response?.data?.detail || '订单提交失败')
  } finally { submitting.value = false }
}
</script>

<style scoped>
.order-create { max-width: 720px; }
</style>

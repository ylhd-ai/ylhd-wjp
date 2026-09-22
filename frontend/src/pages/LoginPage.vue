<template>
  <div class="login-page">
    <n-card class="login-card" title="工业智能订单协同系统">
      <n-form ref="formRef" :model="form" :rules="rules">
        <n-form-item label="企业微信 UserID" path="wecomUserid">
          <n-input v-model:value="form.wecomUserid" placeholder="请输入企微 UserID" />
        </n-form-item>
        <n-form-item label="密码" path="password">
          <n-input v-model:value="form.password" type="password" placeholder="请输入密码" @keyup.enter="handleLogin" />
        </n-form-item>
      </n-form>
      <n-button type="primary" block :loading="loading" @click="handleLogin">登 录</n-button>
    </n-card>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { NForm, NFormItem, NInput, NButton, NCard, useMessage } from 'naive-ui'
import { useAuth } from '../hooks/useAuth'

const router = useRouter()
const message = useMessage()
const { doLogin } = useAuth()
const loading = ref(false)
const demoLoginUser = import.meta.env.VITE_DEMO_LOGIN_USER || ''
const demoLoginPassword = import.meta.env.VITE_DEMO_LOGIN_PASSWORD || ''
const form = reactive({ wecomUserid: demoLoginUser, password: demoLoginPassword })
const rules = {
  wecomUserid: [{ required: true, message: '请输入企微 UserID' }],
  password: [{ required: true, message: '请输入密码' }]
}

async function handleLogin() {
  loading.value = true
  try {
    await doLogin(form.wecomUserid, form.password)
    message.success('登录成功')
    router.push('/dashboard')
  } catch (e) {
    message.error(e.response?.data?.detail || '登录失败')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  display: flex; justify-content: center; align-items: center;
  min-height: 100vh; background: #f5f7fa;
}
.login-card { width: 400px; }
</style>

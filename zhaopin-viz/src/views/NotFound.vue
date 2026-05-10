<script setup>
import { useRouter } from 'vue-router'
const router = useRouter()
</script>

<template>
  <div class="notfound">
    <div class="code">404</div>
    <div class="tip">页面不存在</div>
    <button class="back" @click="router.push('/')">返回数据大屏</button>
  </div>
</template>

<style scoped>
.notfound {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 20px;
  min-height: 80vh;
}
.code {
  font-size: 96px;
  font-weight: 800;
  color: #1e293b;
  letter-spacing: 8px;
}
.tip {
  color: #64748b;
  font-size: 16px;
}
.back {
  margin-top: 10px;
  padding: 10px 28px;
  border: 1px solid #334155;
  border-radius: 8px;
  background: #111827;
  color: #40c9c6;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.25s;
}
.back:hover {
  border-color: #40c9c6;
  background: #1e293b;
}
</style>

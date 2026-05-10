<script setup>
import { ref } from 'vue'
import axios from 'axios'

const props = defineProps({
  title: String
})
const emit = defineEmits(['close'])

const items = ref([])
const mode = ref('')
const loading = ref(false)

const load = async (type, value) => {
  loading.value = true
  try {
    const res = await axios.get('http://127.0.0.1:5000/api/drill-down', {
      params: { type, value }
    })
    if (res.data.code === 200) {
      items.value = res.data.data
      mode.value = res.data.mode || ''
    }
  } catch (e) {
    items.value = []
    mode.value = ''
  } finally {
    loading.value = false
  }
}

defineExpose({ load })
</script>

<template>
  <div class="modal-overlay" @click.self="emit('close')">
    <div class="modal-box">
      <div class="modal-header">
        <h3>{{ title }}</h3>
        <button class="close-btn" @click="emit('close')">✕</button>
      </div>
      <div v-if="loading" class="modal-loading">加载中...</div>
      <div v-else class="modal-body">
        <div v-for="(item, idx) in items" :key="idx" class="modal-row">
          <span class="rank">{{ idx + 1 }}</span>
          <span class="name">{{ item.name }}</span>
          <template v-if="mode === 'jobs'">
            <span class="stat company-tag">{{ item.company }}</span>
            <span class="stat salary-highlight">{{ item.avg_salary }} 元</span>
          </template>
          <template v-else>
            <span class="stat">{{ item.count }} 个岗位</span>
            <span class="stat">均薪 {{ item.avg_salary }} 元</span>
          </template>
        </div>
        <div v-if="!items.length && !loading" class="empty">暂无数据</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.modal-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.6); z-index: 1000; display: flex; align-items: center; justify-content: center; }
.modal-box { background: #1e2f28; border: 1px solid #3d5e4e; border-radius: 12px; width: 480px; max-height: 70vh; display: flex; flex-direction: column; overflow: hidden; }
.modal-header { display: flex; justify-content: space-between; align-items: center; padding: 16px 20px; border-bottom: 1px solid #3d5e4e; }
.modal-header h3 { margin: 0; color: #7ab89e; font-size: 16px; }
.close-btn { background: none; border: none; color: #6d8a7b; font-size: 18px; cursor: pointer; }
.close-btn:hover { color: #e6ece8; }
.modal-loading { text-align: center; padding: 30px; color: #6d8a7b; }
.modal-body { padding: 10px 20px 20px; overflow-y: auto; flex: 1; }
.modal-row { display: flex; align-items: center; gap: 12px; padding: 10px 0; border-bottom: 1px solid #3d5e4e; }
.modal-row:last-child { border-bottom: none; }
.rank { width: 24px; height: 24px; border-radius: 50%; background: rgba(38, 58, 50, 0.7); text-align: center; line-height: 24px; font-size: 12px; color: #8fa89b; flex-shrink: 0; }
.name { flex: 1; color: #e6ece8; font-size: 14px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.stat { color: #6d8a7b; font-size: 12px; white-space: nowrap; }
.stat:last-child { color: #c9a962; }
.company-tag { color: #6d8a7b !important; }
.salary-highlight { color: #c9a962 !important; }
.empty { text-align: center; color: #6d8a7b; padding: 30px; }
</style>

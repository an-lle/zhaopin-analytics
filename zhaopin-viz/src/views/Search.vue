<script setup>
import { ref, reactive, onMounted } from 'vue'
import axios from 'axios'

const keyword = ref('')
const province = ref('')
const provinceList = ref([])
const edu = ref('')
const exp = ref('')
const salaryMin = ref('')
const results = ref([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)

onMounted(() => {
  axios.get('http://127.0.0.1:5000/api/province-list').then(res => {
    if (res.data.code === 200) provinceList.value = res.data.data
  }).catch(() => {})
})

const search = async (p = 1) => {
  loading.value = true
  page.value = p
  const params = { page: p }
  if (keyword.value) params.keyword = keyword.value
  if (province.value) params.province = province.value
  if (edu.value) params.edu = edu.value
  if (exp.value) params.exp = exp.value
  if (salaryMin.value) params.salary_min = salaryMin.value

  try {
    const res = await axios.get('http://127.0.0.1:5000/api/search-jobs', { params })
    if (res.data.code === 200) {
      results.value = res.data.data.items
      total.value = res.data.data.total
    }
  } catch (e) {
    results.value = []
  } finally {
    loading.value = false
  }
}

const totalPages = () => Math.ceil(total.value / 20)

const fmtSalary = (s) => {
  if (!s) return '面议'
  if (s >= 1000) return (s / 1000).toFixed(1) + 'k'
  return s + '元'
}
</script>

<template>
  <div class="search-page">
    <div class="search-bar">
      <input v-model="keyword" @keyup.enter="search(1)" placeholder="搜索岗位或公司..." class="kw-input" />
      <select v-model="province" class="filter-select">
        <option value="">全国</option>
        <option v-for="p in provinceList" :key="p" :value="p">{{ p }}</option>
      </select>
      <select v-model="edu" class="filter-select">
        <option value="">学历不限</option>
        <option value="大专">大专</option>
        <option value="本科">本科</option>
        <option value="硕士">硕士</option>
        <option value="博士">博士</option>
      </select>
      <select v-model="exp" class="filter-select">
        <option value="">经验不限</option>
        <option value="应届">应届</option>
        <option value="1-3年">1-3年</option>
        <option value="3-5年">3-5年</option>
        <option value="5-10年">5-10年</option>
      </select>
      <input v-model="salaryMin" placeholder="最低薪资" class="filter-input" type="number" />
      <button @click="search(1)" :disabled="loading" class="search-btn">搜索</button>
    </div>

    <div v-if="total" class="result-count">共 {{ total }} 条结果</div>

    <div v-if="loading" class="loading">搜索中...</div>

    <div class="result-list" v-if="!loading">
      <div v-for="(item, idx) in results" :key="idx" class="job-card">
        <div class="card-top">
          <span class="job-title">{{ item.job_title }}</span>
          <span class="job-salary">{{ fmtSalary(item.avg_salary) }}</span>
        </div>
        <div class="card-bottom">
          <span>{{ item.company_name }}</span>
          <span>{{ item.location }}</span>
        </div>
      </div>
    </div>

    <div v-if="totalPages() > 1" class="pagination">
      <button :disabled="page <= 1" @click="search(page - 1)">上一页</button>
      <span>{{ page }} / {{ totalPages() }}</span>
      <button :disabled="page >= totalPages()" @click="search(page + 1)">下一页</button>
    </div>
  </div>
</template>

<style scoped>
.search-page { padding: 20px 30px; flex: 1; display: flex; flex-direction: column; gap: 20px; background: transparent; }
.search-bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
.kw-input { flex: 1; min-width: 200px; padding: 10px 14px; border-radius: 6px; border: 1px solid #3d5e4e; background: #243830; color: #e6ece8; font-size: 14px; outline: none; }
.kw-input:focus { border-color: #6db89a; }
.filter-input { width: 100px; padding: 10px; border-radius: 6px; border: 1px solid #3d5e4e; background: #243830; color: #e6ece8; font-size: 13px; outline: none; }
.filter-select { padding: 10px; border-radius: 6px; border: 1px solid #3d5e4e; background: rgba(38, 58, 50, 0.85); color: #e6ece8; font-size: 13px; outline: none; cursor: pointer; }
.search-btn { padding: 10px 24px; border: none; border-radius: 6px; background: #6db89a; color: #1a2a22; font-weight: bold; cursor: pointer; font-size: 14px; }
.search-btn:disabled { opacity: 0.5; cursor: not-allowed; }
.result-count { color: #6d8a7b; font-size: 13px; }
.loading { text-align: center; color: #6db89a; padding: 40px; }
.result-list { display: flex; flex-direction: column; gap: 8px; }
.job-card { background: rgba(38, 58, 50, 0.7); border: 1px solid #3d5e4e; border-radius: 8px; padding: 14px 18px; transition: border-color 0.2s; }
.job-card:hover { border-color: #4d7260; }
.card-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
.job-title { color: #e6ece8; font-weight: 600; font-size: 15px; }
.job-salary { color: #c9a962; font-weight: 700; font-size: 15px; white-space: nowrap; margin-left: 12px; }
.card-bottom { display: flex; gap: 20px; color: #6d8a7b; font-size: 13px; }
.pagination { display: flex; justify-content: center; align-items: center; gap: 16px; padding: 10px 0; }
.pagination button { padding: 6px 16px; border: 1px solid #3d5e4e; border-radius: 5px; background: rgba(38, 58, 50, 0.85); color: #e6ece8; cursor: pointer; }
.pagination button:disabled { opacity: 0.4; cursor: not-allowed; }
.pagination span { color: #8fa89b; }
</style>

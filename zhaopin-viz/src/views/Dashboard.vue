<script setup>
import { ref, onMounted, onUnmounted, reactive, nextTick } from 'vue'
import * as echarts from 'echarts'
import 'echarts-wordcloud'
import axios from 'axios'
import CountUp from '../components/CountUp.vue'
import DetailModal from '../components/DetailModal.vue'

// 下钻弹窗
const modalRef = ref(null)
const modalTitle = ref('')
const showModal = async (title, type, value) => {
  modalTitle.value = title
  await nextTick()
  modalRef.value?.load(type, value)
}

// ---------------------------------------------------------
// 1. 定义 DOM 引用 (7 个图表容器)
// ---------------------------------------------------------
const eduPieRef = ref(null)
const salaryBarRef = ref(null)
const mapRef = ref(null)
const topCompanyBarRef = ref(null) // 新增：中间底部企业排行
const wordCloudRef = ref(null)
const categoryPieRef = ref(null)   // 新增：右侧中间岗位大类
const expPieRef = ref(null)        // 新增：右侧底部经验要求

// ---------------------------------------------------------
// 2. 核心指标数据
// ---------------------------------------------------------
const metrics = reactive({ totalJobs: 0, avgSalary: 0, totalCompanies: 0 })
const selectedProvince = ref('')
const provinceList = ref([])

// 根据省份参数拼接 URL
const apiUrl = (path) => {
  const sep = path.includes('?') ? '&' : '?'
  return selectedProvince.value ? `http://127.0.0.1:5000${path}${sep}province=${encodeURIComponent(selectedProvince.value)}` : `http://127.0.0.1:5000${path}`
}

// 核心 fetch 函数，所有图表数据统一从这里拉取
const fetchAllData = (province) => {
  const separator = '?'
  const provinceParam = province ? `${separator}province=${encodeURIComponent(province)}` : ''

  axios.get(`http://127.0.0.1:5000/api/core-metrics${provinceParam}`).then(res => {
    if (res.data.code === 200) Object.assign(metrics, res.data.data)
  })
  axios.get(`http://127.0.0.1:5000/api/edu-stats${provinceParam}`).then(res => {
    if (res.data.code === 200) eduChart.setOption({ series: [{ data: res.data.data }] })
  })
  axios.get(`http://127.0.0.1:5000/api/salary-stats${provinceParam}`).then(res => {
    if (res.data.code === 200) salaryChart.setOption({ xAxis: { data: res.data.data.categories }, series: [{ data: res.data.data.values }] })
  })
  axios.get(`http://127.0.0.1:5000/api/top-companies${provinceParam}`).then(res => {
    if (res.data.code === 200) topCompanyChart.setOption({ yAxis: { data: res.data.data.categories }, series: [{ data: res.data.data.values }] })
  })
  axios.get(`http://127.0.0.1:5000/api/map-stats${provinceParam}`).then(res => {
    if (res.data.code === 200) {
      const mapData = res.data.data
      const maxVal = Math.max(...mapData.map(item => item.value)) || 100
      mapChart.setOption({ visualMap: { max: maxVal }, series: [{ data: mapData }] })
    }
  })
  axios.get(`http://127.0.0.1:5000/api/wordcloud-stats${provinceParam}`).then(res => {
    if (res.data.code === 200) wordCloudChart.setOption({ series: [{ data: res.data.data }] })
  })
  axios.get(`http://127.0.0.1:5000/api/job-category-stats${provinceParam}`).then(res => {
    if (res.data.code === 200) categoryChart.setOption({ series: [{ data: res.data.data }] })
  })
  axios.get(`http://127.0.0.1:5000/api/exp-stats${provinceParam}`).then(res => {
    if (res.data.code === 200) expChart.setOption({ series: [{ data: res.data.data }] })
  })
}

let eduChart, salaryChart, mapChart, topCompanyChart, wordCloudChart, categoryChart, expChart

onMounted(() => {
  // --- 初始化所有 7 个 ECharts 实例 ---
  eduChart = echarts.init(eduPieRef.value)
  salaryChart = echarts.init(salaryBarRef.value)
  mapChart = echarts.init(mapRef.value)
  topCompanyChart = echarts.init(topCompanyBarRef.value)
  wordCloudChart = echarts.init(wordCloudRef.value)
  categoryChart = echarts.init(categoryPieRef.value)
  expChart = echarts.init(expPieRef.value)

  // 设置各图表初始空配置
  eduChart.setOption({
    title: { text: '学历要求占比', left: 'center', textStyle: { color: '#6db89a', fontSize: 14 } },
    tooltip: { trigger: 'item' },
    legend: { bottom: '2%', textStyle: { color: '#6d8a7b', fontSize: 10 } },
    series: [{ type: 'pie', radius: ['40%', '60%'], itemStyle: { borderRadius: 8, borderColor: '#243830', borderWidth: 2 }, data: [] }]
  })
  eduChart.on('click', (params) => {
    if (params.name) showModal(`${params.name}学历 — Top 10 公司`, 'edu', params.name)
  })

  salaryChart.setOption({
    title: { text: '各学历平均薪资', left: 'center', textStyle: { color: '#6db89a', fontSize: 14 } },
    grid: { left: '15%', bottom: '15%', top: '25%' },
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', axisLabel: { color: '#6d8a7b', fontSize: 10 } },
    yAxis: { type: 'value', axisLabel: { color: '#6d8a7b', fontSize: 10 }, splitLine: { lineStyle: { color: '#3d5e4e' } } },
    series: [{ type: 'bar', itemStyle: { color: '#6db89a' } }]
  })

  // 中国地图底包加载（一次性）
  mapChart.showLoading({ text: '地图骨架拉取中...', color: '#6db89a', maskColor: 'rgba(30, 48, 40, 0.8)' })
  axios.get('https://unpkg.com/echarts@4.9.0/map/json/china.json').then(geoRes => {
    echarts.registerMap('china', geoRes.data)
    mapChart.setOption({
      title: { text: '全国招聘岗位热力分布', left: 'center', top: '2%', textStyle: { color: '#6db89a', fontSize: 16 } },
      tooltip: { trigger: 'item', formatter: '{b}<br/>岗位数量：{c} 个' },
      visualMap: { min: 0, max: 100, left: '5%', bottom: '5%', text: ['高', '低'], textStyle: { color: '#8fa89b' }, inRange: { color: ['#cfe4d8', '#7dbfa0', '#4d9a78', '#317a5a', '#1d5a40'] } },
      series: [{ type: 'map', map: 'china', roam: true, label: { show: false }, emphasis: { label: { color: '#e6ece8' }, itemStyle: { areaColor: '#c9a962' } } }]
    })
    mapChart.hideLoading()
    // 初始拉取地图数据
    axios.get(apiUrl('/api/map-stats')).then(res => {
      if (res.data.code === 200) {
        const mapData = res.data.data
        const maxVal = Math.max(...mapData.map(item => item.value)) || 100
        mapChart.setOption({ visualMap: { max: maxVal }, series: [{ data: mapData }] })
      }
    })
    // 地图省份点击下钻
    mapChart.on('click', (params) => {
      if (params.name) showModal(`${params.name} — Top 10 招聘公司`, 'province', params.name)
    })
  }).catch(err => {
    console.error("地图底包拉取失败，请检查网络！", err)
    mapChart.hideLoading()
  })

  topCompanyChart.setOption({
    title: { text: '发布岗位数 Top 10 企业', left: 'center', textStyle: { color: '#c9a962', fontSize: 14 } },
    tooltip: { trigger: 'axis' },
    grid: { left: '25%', right: '10%', top: '20%', bottom: '5%' },
    xAxis: { type: 'value', show: false },
    yAxis: { type: 'category', axisLabel: { color: '#8fa89b', fontSize: 10, width: 80, overflow: 'truncate' } },
    series: [{
      type: 'bar', barWidth: '50%',
      label: { show: true, position: 'right', color: '#e6ece8', fontSize: 10 },
      itemStyle: { color: '#c9a962', borderRadius: [0, 5, 5, 0] }
    }]
  })
  topCompanyChart.on('click', (params) => {
    if (params.name) showModal(`${params.name} — 招聘岗位`, 'company', params.name)
  })
  wordCloudChart.setOption({
    title: { text: '招聘热门关键词', left: 'center', textStyle: { color: '#6db89a', fontSize: 14 } },
    series: [{
      type: 'wordCloud', top: '15%', sizeRange: [12, 35], rotationRange: [0, 0],
      textStyle: { fontWeight: 'bold', color: () => `rgb(${[Math.round(Math.random()*70)+100, Math.round(Math.random()*55)+145, Math.round(Math.random()*55)+130].join(',')})` },
      data: []
    }]
  })
  categoryChart.setOption({
    title: { text: '岗位类别分布', left: 'center', textStyle: { color: '#6db89a', fontSize: 14 } },
    tooltip: { trigger: 'item' },
    series: [{
      type: 'pie', radius: [10, 60], center: ['50%', '60%'], roseType: 'area',
      itemStyle: { borderRadius: 5 }, label: { color: '#8fa89b', fontSize: 9 }, data: []
    }]
  })
  expChart.setOption({
    title: { text: '经验要求分布', left: 'center', textStyle: { color: '#6db89a', fontSize: 14 } },
    tooltip: { trigger: 'item' },
    series: [{
      type: 'pie', radius: ['40%', '60%'], center: ['50%', '55%'],
      itemStyle: { borderRadius: 5, borderColor: '#243830', borderWidth: 2 },
      label: { color: '#8fa89b', fontSize: 10 }, data: []
    }]
  })

  // 拉取省份列表 + 全部数据
  axios.get('http://127.0.0.1:5000/api/province-list').then(res => {
    if (res.data.code === 200) provinceList.value = res.data.data
  })
  fetchAllData('')

  // 响应式监听
  const onResize = () => {
    [eduChart, salaryChart, mapChart, topCompanyChart, wordCloudChart, categoryChart, expChart].forEach(c => c.resize())
  }
  window.addEventListener('resize', onResize)

  // 30 秒轮询核心指标
  const pollTimer = setInterval(() => {
    const provinceParam = selectedProvince.value ? `?province=${encodeURIComponent(selectedProvince.value)}` : ''
    axios.get(`http://127.0.0.1:5000/api/core-metrics${provinceParam}`).then(res => {
      if (res.data.code === 200) Object.assign(metrics, res.data.data)
    })
  }, 30000)

  onUnmounted(() => {
    clearInterval(pollTimer)
    window.removeEventListener('resize', onResize)
    ;[eduChart, salaryChart, mapChart, topCompanyChart, wordCloudChart, categoryChart, expChart].forEach(c => c.dispose())
  })
})
</script>

<template>
  <div class="dashboard-container">
    <header class="dashboard-header">
      <h1>基于 Python 的招聘数据可视化大屏</h1>
      <div class="city-filter">
        <select v-model="selectedProvince" @change="fetchAllData(selectedProvince)">
          <option value="">全国</option>
          <option v-for="p in provinceList" :key="p" :value="p">{{ p }}</option>
        </select>
      </div>
    </header>

    <div class="main-content">
      <div class="side-panel">
        <div class="chart-box" ref="eduPieRef"></div>
        <div class="chart-box" ref="salaryBarRef"></div>
      </div>

      <div class="center-panel">
        <div class="metrics-container">
          <div class="metric-card"><div class="label">采集职位总数</div><div class="value"><CountUp :target="metrics.totalJobs" /><span class="unit">个</span></div></div>
          <div class="metric-card"><div class="label">平均薪资水平</div><div class="value"><CountUp :target="Number(metrics.avgSalary)" /><span class="unit">元</span></div></div>
          <div class="metric-card"><div class="label">入驻企业总数</div><div class="value"><CountUp :target="metrics.totalCompanies" /><span class="unit">家</span></div></div>
        </div>
        <div class="map-box" ref="mapRef"></div>
        <div class="top-company-box" ref="topCompanyBarRef"></div>
      </div>

      <div class="side-panel">
        <div class="chart-box" ref="wordCloudRef"></div>
        <div class="chart-box" ref="categoryPieRef"></div>
        <div class="chart-box" ref="expPieRef"></div>
      </div>
    </div>
    <DetailModal v-if="modalTitle" ref="modalRef" :title="modalTitle" @close="modalTitle = ''" />
  </div>
</template>

<style scoped>
.dashboard-container { flex: 1; display: flex; flex-direction: column; padding: 10px 15px; box-sizing: border-box; background: transparent; }
.dashboard-header { display: flex; justify-content: center; align-items: center; position: relative; }
.dashboard-header h1 { margin: 0; line-height: 50px; text-align: center; color: #6db89a; letter-spacing: 4px; font-size: 26px; }
.city-filter { position: absolute; right: 0; top: 50%; transform: translateY(-50%); }
.city-filter select { padding: 6px 12px; border: 1px solid #3d5e4e; border-radius: 6px; background: rgba(38, 58, 50, 0.85); color: #e6ece8; font-size: 13px; cursor: pointer; outline: none; }
.city-filter select:focus { border-color: #6db89a; }

.main-content { flex: 1; display: flex; gap: 15px; }

/* 侧边栏和图表盒子 */
.side-panel { flex: 2.5; display: flex; flex-direction: column; gap: 15px; }
.chart-box { background-color: rgba(38, 58, 50, 0.7); border: 1px solid #3d5e4e; border-radius: 8px; flex: 1; min-height: 250px; padding-top: 10px; position: relative; }

/* 中间面板 */
.center-panel { flex: 5; display: flex; flex-direction: column; gap: 15px; }
.metrics-container { display: flex; gap: 15px; height: 90px; }
.metric-card { flex: 1; background: linear-gradient(135deg, rgba(38, 58, 50, 0.9) 0%, rgba(30, 48, 40, 0.9) 100%); border: 1px solid #3d5e4e; border-radius: 8px; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.metric-card .label { color: #8fa89b; font-size: 14px; margin-bottom: 5px; }
.metric-card .value { color: #c9a962; font-size: 28px; font-weight: bold; }
.metric-card .unit { font-size: 12px; margin-left: 4px; color: #6d8a7b; }

.map-box { flex: 2.5; background-color: rgba(38, 58, 50, 0.5); border: 1px solid #3d5e4e; border-radius: 8px; min-height: 400px; }
.top-company-box { flex: 1.2; background-color: rgba(38, 58, 50, 0.7); border: 1px solid #3d5e4e; border-radius: 8px; min-height: 200px; padding-top: 10px; }
</style>
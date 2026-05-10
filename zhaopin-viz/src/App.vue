<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import AnimatedBackground from './components/AnimatedBackground.vue'

const router = useRouter()
const bgRef = ref(null)
const uploadInput = ref(null)
const hasBgImage = ref(!!localStorage.getItem('bg_image'))

const triggerUpload = () => {
  uploadInput.value?.click()
}

const handleBgUpload = async (event) => {
  const file = event.target.files[0]
  if (!file) return

  const formData = new FormData()
  formData.append('image', file)

  try {
    const res = await fetch('http://127.0.0.1:5000/api/upload-bg', {
      method: 'POST',
      body: formData
    })
    const data = await res.json()
    if (data.code === 200) {
      localStorage.setItem('bg_image', data.data.url)
      hasBgImage.value = true
      bgRef.value?.refresh()
    } else {
      alert('上传失败：' + data.message)
    }
  } catch (e) {
    alert('上传失败，请检查后端服务')
  }
  // 重置 input 以便重复上传同一文件
  event.target.value = ''
}

const clearBg = () => {
  localStorage.removeItem('bg_image')
  hasBgImage.value = false
  bgRef.value?.refresh()
}
</script>

<template>
  <div class="app-wrapper">
    <AnimatedBackground ref="bgRef" />
    <header class="top-nav">
      <span class="logo" @click="router.push('/')">招聘数据可视化大屏</span>
      <nav class="nav-links">
        <router-link to="/" exact-active-class="active-link">数据大屏</router-link>
        <router-link to="/search" active-class="active-link">岗位搜索</router-link>
        <router-link to="/chat" active-class="active-link">AI 助手</router-link>
        <span class="nav-sep"></span>
        <button class="bg-btn" @click="triggerUpload" title="上传自定义背景图">🖼 换背景</button>
        <button v-if="hasBgImage" class="bg-btn clear-btn" @click="clearBg" title="恢复默认背景">✕</button>
        <input ref="uploadInput" type="file" accept="image/*" @change="handleBgUpload" hidden />
      </nav>
    </header>
    <main class="main-area">
      <router-view />
    </main>
  </div>
</template>

<style>
* { box-sizing: border-box; margin: 0; padding: 0; }

html, body {
  margin: 0;
  padding: 0;
  background: #7d988d;
  color: #e6ece8;
  font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
  overflow-x: hidden;
  width: 100%;
  height: 100%;
}

#app {
  width: 100%;
  max-width: none;
  padding: 0;
  margin: 0;
  text-align: left;
}

a { text-decoration: none; }
</style>

<style scoped>
.app-wrapper {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  position: relative;
  z-index: 2;
}

.top-nav {
  position: sticky;
  top: 0;
  z-index: 999;
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: 52px;
  padding: 0 30px;
  background: rgba(32, 52, 43, 0.88);
  border-bottom: 1px solid #3d5e4e;
  backdrop-filter: blur(12px);
}

.logo {
  color: #7ab89e;
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 2px;
  cursor: pointer;
  user-select: none;
}

.nav-links {
  display: flex;
  gap: 6px;
  align-items: center;
}

.nav-links a {
  padding: 6px 18px;
  border-radius: 6px;
  color: #8fa89b;
  font-size: 14px;
  transition: all 0.25s;
}

.nav-links a:hover {
  color: #e6ece8;
  background: rgba(140, 185, 160, 0.08);
}

.nav-links a.active-link {
  color: #e6ece8;
  background: rgba(61, 94, 78, 0.55);
}

.nav-sep {
  width: 1px;
  height: 20px;
  background: #3d5e4e;
  margin: 0 4px;
}

.bg-btn {
  background: transparent;
  border: 1px solid #3d5e4e;
  color: #8fa89b;
  padding: 4px 12px;
  border-radius: 5px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}

.bg-btn:hover {
  border-color: #6db89a;
  color: #6db89a;
}

.clear-btn {
  padding: 4px 8px;
  font-size: 12px;
}

.main-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  position: relative;
  z-index: 1;
}

/* 路由过渡动画 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

const canvasRef = ref(null)
const bgImage = ref('')
let animId = null
let ctx = null
let width = 0
let height = 0
let dropsFar = []
let dropsMid = []
let dropsNear = []
let splashes = []
let time = 0

function createDrop(layer) {
  const x = Math.random() * (width + 400) - 200
  const y = Math.random() * -height
  switch (layer) {
    case 'far':
      return { x, y, length: 6 + Math.random() * 12, speed: 9 + Math.random() * 10, opacity: 0.06 + Math.random() * 0.10, width: 0.7, head: false }
    case 'mid':
      return { x, y, length: 12 + Math.random() * 20, speed: 7 + Math.random() * 8, opacity: 0.13 + Math.random() * 0.18, width: 1.2, head: true }
    case 'near':
      return { x, y, length: 18 + Math.random() * 28, speed: 5 + Math.random() * 6, opacity: 0.22 + Math.random() * 0.25, width: 1.8, head: true }
  }
}

function initDrops() {
  dropsFar = []; dropsMid = []; dropsNear = []
  for (let i = 0; i < 200; i++) dropsFar.push(createDrop('far'))
  for (let i = 0; i < 280; i++) dropsMid.push(createDrop('mid'))
  for (let i = 0; i < 80; i++) dropsNear.push(createDrop('near'))
  splashes = []
}

const loadBg = () => {
  const saved = localStorage.getItem('bg_image')
  if (saved) bgImage.value = saved
  else bgImage.value = ''
}

function resetDrop(d, layer) {
  d.y = Math.random() * -60 - 10
  d.x = Math.random() * (width + 400) - 200
  switch (layer) {
    case 'far':
      d.length = 6 + Math.random() * 12
      d.speed = 9 + Math.random() * 10
      d.opacity = 0.06 + Math.random() * 0.10
      break
    case 'mid':
      d.length = 12 + Math.random() * 20
      d.speed = 7 + Math.random() * 8
      d.opacity = 0.13 + Math.random() * 0.18
      break
    case 'near':
      d.length = 18 + Math.random() * 28
      d.speed = 5 + Math.random() * 6
      d.opacity = 0.22 + Math.random() * 0.25
      break
  }
}

function spawnSplash(x, y, opacity) {
  const count = 3 + Math.floor(Math.random() * 4)
  for (let i = 0; i < count; i++) {
    const angle = Math.random() * Math.PI * 2
    const dist = 1 + Math.random() * 3
    splashes.push({
      x: x + Math.cos(angle) * dist,
      y: y + Math.sin(angle) * dist,
      vx: Math.cos(angle) * (0.3 + Math.random() * 0.8),
      vy: Math.sin(angle) * (0.3 + Math.random() * 0.8) - 1.5,
      life: 1,
      decay: 0.02 + Math.random() * 0.04,
      opacity
    })
  }
}

onMounted(() => {
  loadBg()
  window.addEventListener('storage', loadBg)

  const canvas = canvasRef.value
  if (!canvas) return
  ctx = canvas.getContext('2d')

  const resize = () => {
    width = window.innerWidth
    height = window.innerHeight
    canvas.width = width
    canvas.height = height
    initDrops()
  }
  resize()
  window.addEventListener('resize', resize)

  function draw() {
    if (!ctx) return
    time++
    ctx.clearRect(0, 0, width, height)

    // 微风摆动 — 模拟江南细雨随风飘摇
    const windAngle = 0.12 + Math.sin(time * 0.003) * 0.06 + Math.cos(time * 0.007) * 0.03

    function renderLayer(dropsArray, layer) {
      for (const d of dropsArray) {
        const endX = d.x + d.length * windAngle
        const endY = d.y + d.length

        // 雨滴主体线
        ctx.beginPath()
        ctx.moveTo(d.x, d.y)
        ctx.lineTo(endX, endY)
        ctx.strokeStyle = `rgba(170, 215, 195, ${d.opacity})`
        ctx.lineWidth = d.width
        ctx.lineCap = 'round'
        ctx.stroke()

        // 雨滴头部亮点
        if (d.head) {
          ctx.beginPath()
          ctx.arc(endX, endY, d.width * 0.8, 0, Math.PI * 2)
          ctx.fillStyle = `rgba(200, 235, 220, ${d.opacity * 1.4})`
          ctx.fill()
        }

        // 更新位置
        d.y += d.speed
        d.x += windAngle * 0.5

        // 溅射触发
        const splashZone = height - 30 - Math.random() * 50
        if (d.y > splashZone && d.y - d.speed <= splashZone && Math.random() < 0.25) {
          spawnSplash(endX, height - 20 - Math.random() * 30, d.opacity)
        }

        // 重置
        if (d.y > height + 30) resetDrop(d, layer)
        if (d.x < -200) d.x = width + 150
        if (d.x > width + 200) d.x = -150
      }
    }

    renderLayer(dropsFar, 'far')
    renderLayer(dropsMid, 'mid')
    renderLayer(dropsNear, 'near')

    // 渲染溅射粒子
    for (let i = splashes.length - 1; i >= 0; i--) {
      const s = splashes[i]
      s.x += s.vx
      s.y += s.vy
      s.vy += 0.06 // 微重力
      s.life -= s.decay
      if (s.life <= 0) {
        splashes.splice(i, 1)
        continue
      }
      ctx.beginPath()
      ctx.arc(s.x, s.y, 0.8, 0, Math.PI * 2)
      ctx.fillStyle = `rgba(180, 220, 200, ${s.opacity * s.life})`
      ctx.fill()
    }

    animId = requestAnimationFrame(draw)
  }
  draw()
})

onUnmounted(() => {
  window.removeEventListener('storage', loadBg)
  if (animId) cancelAnimationFrame(animId)
})

const refresh = () => loadBg()
defineExpose({ refresh })
</script>

<template>
  <div class="rain-bg">
    <canvas ref="canvasRef"></canvas>
    <div class="mist-layer"></div>
    <div class="mist-float"></div>
    <div class="fog-bottom"></div>
    <div v-if="bgImage" class="bg-image-layer" :style="{ backgroundImage: `url(${bgImage})` }"></div>
  </div>
</template>

<style scoped>
.rain-bg {
  position: absolute;
  inset: 0;
  z-index: 0;
  background: linear-gradient(175deg, #93ada2 0%, #8aa598 40%, #819e90 70%, #789688 100%);
  overflow: hidden;
  pointer-events: none;
}

canvas {
  position: absolute;
  inset: 0;
  z-index: 1;
}

.mist-layer {
  position: absolute;
  inset: 0;
  z-index: 2;
  background:
    radial-gradient(ellipse at 15% 40%, rgba(180, 220, 200, 0.12) 0%, transparent 50%),
    radial-gradient(ellipse at 75% 25%, rgba(200, 230, 215, 0.10) 0%, transparent 45%),
    radial-gradient(ellipse at 45% 65%, rgba(160, 210, 190, 0.11) 0%, transparent 55%),
    radial-gradient(ellipse at 60% 80%, rgba(170, 200, 185, 0.09) 0%, transparent 40%);
}

/* 飘动雾气层 */
.mist-float {
  position: absolute;
  inset: 0;
  z-index: 2;
  background:
    radial-gradient(ellipse at 30% 55%, rgba(190, 225, 205, 0.07) 0%, transparent 60%),
    radial-gradient(ellipse at 70% 45%, rgba(185, 220, 200, 0.06) 0%, transparent 55%);
  animation: mistDrift 28s ease-in-out infinite;
}

@keyframes mistDrift {
  0%, 100% { transform: translateX(0) scale(1); }
  25% { transform: translateX(2%) scale(1.03); }
  50% { transform: translateX(-1%) scale(0.98); }
  75% { transform: translateX(-2%) scale(1.02); }
}

.fog-bottom {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 40%;
  z-index: 3;
  background:
    linear-gradient(to top, rgba(150, 205, 185, 0.16) 0%, rgba(140, 195, 175, 0.10) 30%, transparent 100%);
}

.bg-image-layer {
  position: absolute;
  inset: 0;
  z-index: 4;
  background-size: cover;
  background-position: center;
  opacity: 0.50;
  mix-blend-mode: soft-light;
}
</style>

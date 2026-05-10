<script setup>
import { ref, watch, onUnmounted } from 'vue'

const props = defineProps({
  target: { type: Number, required: true },
  duration: { type: Number, default: 800 }
})

const display = ref(0)
let timer = null

const animate = (from, to) => {
  clearInterval(timer)
  const start = performance.now()
  timer = setInterval(() => {
    const elapsed = performance.now() - start
    const progress = Math.min(elapsed / props.duration, 1)
    // easeOutCubic
    const eased = 1 - Math.pow(1 - progress, 3)
    display.value = Math.round(from + (to - from) * eased)
    if (progress >= 1) {
      display.value = to
      clearInterval(timer)
    }
  }, 16)
}

watch(() => props.target, (newVal, oldVal) => {
  animate(oldVal ?? 0, newVal)
}, { immediate: true })

onUnmounted(() => clearInterval(timer))
</script>

<template>
  <span>{{ display.toLocaleString() }}</span>
</template>

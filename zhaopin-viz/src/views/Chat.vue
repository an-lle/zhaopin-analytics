<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { marked } from 'marked'
import ChatChart from '../components/ChatChart.vue'

marked.setOptions({ breaks: true, gfm: true })

const genUUID = () => {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID()
  }
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 10)
}

const router = useRouter()
const userInput = ref('')
const selectedImage = ref(null)
const imagePreview = ref('')
const sessionId = ref('')
const isStreaming = ref(false)
const messages = ref([])

// 持久化：保存/加载消息历史
const MESSAGES_KEY = 'chat_messages'

const saveMessages = () => {
  const slim = messages.value.map(m => ({
    role: m.role,
    text: m.text,
    chart: m.chart || null
  }))
  localStorage.setItem(MESSAGES_KEY, JSON.stringify(slim))
}

const loadMessages = () => {
  try {
    const raw = localStorage.getItem(MESSAGES_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      if (Array.isArray(parsed) && parsed.length) {
        messages.value = parsed
        return true
      }
    }
  } catch (e) { /* ignore */ }
  return false
}

onMounted(() => {
  const saved = localStorage.getItem('chat_session_id')
  sessionId.value = saved || genUUID()
  if (!saved) localStorage.setItem('chat_session_id', sessionId.value)

  const restored = loadMessages()
  if (!restored) {
    messages.value = [
      { role: 'assistant', text: '你好！我是数据分析助手。你可以把图表截图发给我，或者向我提问关于招聘市场的数据问题。' }
    ]
  }

  // 如果从 localStorage 恢复了消息，通知后端重建会话
  if (restored) {
    fetch('http://127.0.0.1:5000/api/llm-chat/restore', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: sessionId.value, messages: messages.value })
    }).catch(() => {})
  }
})

const handleImageUpload = (event) => {
  const file = event.target.files[0]
  if (file) {
    selectedImage.value = file
    imagePreview.value = URL.createObjectURL(file)
  }
}

const clearConversation = () => {
  messages.value = [{
    role: 'assistant',
    text: '你好！我是数据分析助手。你可以把图表截图发给我，或者向我提问关于招聘市场的数据问题。'
  }]
  sessionId.value = genUUID()
  localStorage.setItem('chat_session_id', sessionId.value)
  saveMessages()
  fetch('http://127.0.0.1:5000/api/llm-chat/clear', {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: `session_id=${encodeURIComponent(sessionId.value)}`
  }).catch(() => {})
}

const sendMessage = async () => {
  if (isStreaming.value) return
  if (!userInput.value.trim() && !selectedImage.value) return

  isStreaming.value = true

  const userMsg = { role: 'user', text: userInput.value, image: imagePreview.value }
  messages.value.push(userMsg)
  saveMessages()

  const formData = new FormData()
  formData.append('text', userInput.value)
  formData.append('session_id', sessionId.value)
  if (selectedImage.value) formData.append('image', selectedImage.value)

  userInput.value = ''
  selectedImage.value = null
  imagePreview.value = ''

  const assistantMsg = { role: 'assistant', text: '', chart: null, status: '思考中...' }
  messages.value.push(assistantMsg)

  try {
    const response = await fetch('http://127.0.0.1:5000/api/llm-chat/stream', {
      method: 'POST',
      body: formData
    })

    if (!response.ok) {
      assistantMsg.text = `服务器错误 (${response.status})，请确认后端是否正常运行。`
      assistantMsg.status = ''
      return
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const events = buffer.split('\n\n')
      buffer = events.pop()

      for (const event of events) {
        const lines = event.split('\n')
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue
          try {
            const data = JSON.parse(line.slice(6))
            switch (data.type) {
              case 'token':
                assistantMsg.text += data.content
                assistantMsg.status = ''
                break
              case 'status':
                assistantMsg.status = data.content
                break
              case 'chart':
                assistantMsg.chart = {
                  type: data.chart_type,
                  title: data.title,
                  option: data.option
                }
                assistantMsg.status = ''
                break
              case 'done':
                assistantMsg.status = ''
                break
              case 'error':
                assistantMsg.text += data.content
                assistantMsg.status = ''
                break
            }
          } catch (e) {
            buffer = line + '\n' + buffer
          }
        }
      }
    }
  } catch (error) {
    assistantMsg.text = '网络错误，大模型接口调用失败。'
    assistantMsg.status = ''
  } finally {
    isStreaming.value = false
    saveMessages()
    await nextTick()
    const box = document.querySelector('.chat-box')
    if (box) box.scrollTop = box.scrollHeight
  }
}
</script>

<template>
  <div class="chat-container">
    <header class="chat-header">
      <h2>智能数据分析助手</h2>
      <div class="header-actions">
        <button class="clear-btn" @click="clearConversation" :disabled="isStreaming">新建对话</button>
        <button class="back-btn" @click="router.push('/')">返回数据大屏</button>
      </div>
    </header>

    <div class="chat-box">
      <div v-for="(msg, index) in messages" :key="index" :class="['message', msg.role]">
        <div class="bubble">
          <img v-if="msg.image" :src="msg.image" class="msg-img" />
          <ChatChart v-if="msg.chart" :option="msg.chart.option" />
          <div v-if="msg.text" class="msg-text" v-html="marked.parse(msg.text)"></div>
          <span v-if="msg.status" class="status-tag">{{ msg.status }}</span>
        </div>
      </div>
    </div>

    <div class="input-area">
      <div v-if="imagePreview" class="image-preview">
        <img :src="imagePreview" />
        <span class="remove-img" @click="imagePreview = ''; selectedImage = null">✕</span>
      </div>

      <div class="input-controls">
        <label class="upload-btn">
          📎 上传图片
          <input type="file" accept="image/*" @change="handleImageUpload" hidden />
        </label>
        <input
          v-model="userInput"
          @keyup.enter="sendMessage"
          type="text"
          placeholder="问点什么，或者上传数据截图..."
          :disabled="isStreaming"
        />
        <button class="send-btn" @click="sendMessage" :disabled="isStreaming">发送</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.chat-container { flex: 1; display: flex; flex-direction: column; background: transparent; color: #e6ece8; font-family: sans-serif; }
.chat-header { display: flex; justify-content: space-between; align-items: center; padding: 15px 30px; border-bottom: 1px solid #3d5e4e; }
.chat-header h2 { margin: 0; color: #6db89a; }
.header-actions { display: flex; gap: 10px; }
.back-btn { background: rgba(38, 58, 50, 0.85); color: #e6ece8; border: none; padding: 8px 15px; border-radius: 5px; cursor: pointer; }
.clear-btn { background: rgba(48, 75, 62, 0.8); color: #8fa89b; border: 1px solid #4d7260; padding: 8px 15px; border-radius: 5px; cursor: pointer; font-size: 13px; }
.clear-btn:hover { background: #4d7260; color: #e6ece8; }
.chat-box { flex: 1; overflow-y: auto; padding: 20px 30px; display: flex; flex-direction: column; gap: 15px; }
.message { display: flex; max-width: 75%; }
.message.user { align-self: flex-end; flex-direction: row-reverse; }
.message.assistant { align-self: flex-start; }
.bubble { padding: 10px 15px; border-radius: 8px; background-color: rgba(38, 58, 50, 0.7); word-wrap: break-word; }
.message.user .bubble { background-color: #5a9e82; color: #e6ece8; }
.message.assistant .bubble { background-color: rgba(38, 58, 50, 0.7); }
.msg-img { max-width: 200px; border-radius: 5px; margin-bottom: 10px; }
.msg-text { margin: 0; line-height: 1.7; word-wrap: break-word; }
.msg-text :deep(h2) { font-size: 16px; color: #6db89a; margin: 12px 0 6px; border-bottom: 1px solid #3d5e4e; padding-bottom: 4px; }
.msg-text :deep(h3) { font-size: 14px; color: #8fa89b; margin: 10px 0 4px; }
.msg-text :deep(p) { margin: 4px 0; }
.msg-text :deep(ul), .msg-text :deep(ol) { margin: 4px 0; padding-left: 18px; }
.msg-text :deep(li) { margin: 2px 0; }
.msg-text :deep(strong) { color: #c9a962; font-weight: 600; }
.msg-text :deep(code) { background: #243830; padding: 1px 5px; border-radius: 3px; font-size: 12px; color: #a8d8c0; }
.msg-text :deep(pre) { background: #243830; padding: 10px; border-radius: 6px; overflow-x: auto; margin: 6px 0; }
.msg-text :deep(pre code) { background: none; padding: 0; color: #e6ece8; }
.msg-text :deep(blockquote) { border-left: 3px solid #6db89a; padding-left: 10px; margin: 6px 0; color: #8fa89b; }
.msg-text :deep(table) { border-collapse: collapse; margin: 6px 0; width: 100%; font-size: 12px; }
.msg-text :deep(th) { background: rgba(38, 58, 50, 0.7); color: #6db89a; padding: 6px 10px; text-align: left; border: 1px solid #3d5e4e; }
.msg-text :deep(td) { padding: 5px 10px; border: 1px solid #3d5e4e; }
.msg-text :deep(hr) { border: none; border-top: 1px solid #3d5e4e; margin: 10px 0; }
.status-tag { display: inline-block; padding: 2px 10px; margin: 4px 0; background: rgba(109, 184, 154, 0.18); border-radius: 12px; color: #6db89a; font-size: 12px; }
.input-area { padding: 20px 30px; background-color: rgba(30, 48, 40, 0.9); border-top: 1px solid #3d5e4e; }
.image-preview { position: relative; display: inline-block; margin-bottom: 10px; }
.image-preview img { height: 60px; border-radius: 5px; border: 1px solid #6db89a; }
.remove-img { position: absolute; top: -6px; right: -6px; cursor: pointer; font-size: 12px; width: 18px; height: 18px; line-height: 18px; text-align: center; background: #000; border-radius: 50%; color: #fff; }
.input-controls { display: flex; gap: 10px; align-items: center; }
.upload-btn { background: rgba(48, 75, 62, 0.8); padding: 10px 15px; border-radius: 5px; cursor: pointer; font-size: 14px; white-space: nowrap; }
.input-controls input { flex: 1; padding: 12px; border-radius: 5px; border: 1px solid #3d5e4e; background: #243830; color: #e6ece8; outline: none; }
.input-controls input:disabled { opacity: 0.5; }
.send-btn { background: #6db89a; color: #1a2a22; font-weight: bold; border: none; padding: 10px 20px; border-radius: 5px; cursor: pointer; }
.send-btn:disabled { opacity: 0.5; cursor: not-allowed; }
</style>

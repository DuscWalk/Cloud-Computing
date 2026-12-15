<script setup lang="ts">
import { nextTick, onUnmounted, ref } from 'vue'
import { Icon as VanIcon } from 'vant'

const props = defineProps<{
  inputLabel: string
  hint: string
  preview: string
  preparing: boolean
  hasPhoto: boolean
  disabled?: boolean
}>()

const emit = defineEmits<{
  select: [file: File]
}>()

const cameraOpen = ref(false)
const cameraStarting = ref(false)
const cameraError = ref('')
const facingMode = ref<'user' | 'environment'>('user')
const videoEl = ref<HTMLVideoElement | null>(null)
let stream: MediaStream | null = null

function stopCamera() {
  if (stream) {
    stream.getTracks().forEach(track => track.stop())
    stream = null
  }
  if (videoEl.value) videoEl.value.srcObject = null
  cameraOpen.value = false
  cameraStarting.value = false
}

async function openCamera(mode: 'user' | 'environment' = facingMode.value) {
  if (props.disabled || cameraStarting.value) return
  cameraError.value = ''
  if (!navigator.mediaDevices?.getUserMedia) {
    cameraError.value = '当前浏览器不支持网页内摄像头，请直接从相册选择照片。'
    return
  }
  stopCamera()
  facingMode.value = mode
  cameraOpen.value = true
  cameraStarting.value = true
  try {
    const constraints: MediaStreamConstraints = {
      audio: false,
      video: {
        facingMode: { ideal: mode },
        width: { ideal: 1280 },
        height: { ideal: 960 },
      },
    }
    const nextStream = await navigator.mediaDevices.getUserMedia(constraints)
    if (!cameraOpen.value) {
      nextStream.getTracks().forEach(track => track.stop())
      return
    }
    stream = nextStream
    await nextTick()
    if (videoEl.value) {
      videoEl.value.srcObject = stream
      await videoEl.value.play().catch(() => {})
    }
  } catch (err) {
    stopCamera()
    if (err instanceof DOMException && err.name === 'NotAllowedError') {
      cameraError.value = '未获得摄像头权限，请在浏览器中允许访问相机或直接从相册选择。'
    } else if (err instanceof DOMException && err.name === 'NotFoundError') {
      cameraError.value = '未检测到可用摄像头，请从相册选择照片。'
    } else {
      cameraError.value = '无法启动摄像头，请重试或从相册选择照片。'
    }
  } finally {
    cameraStarting.value = false
  }
}

function flipCamera() {
  void openCamera(facingMode.value === 'user' ? 'environment' : 'user')
}

async function captureFrame() {
  const video = videoEl.value
  if (!video || !video.videoWidth || !video.videoHeight) {
    cameraError.value = '摄像头画面尚未就绪，请稍候再试。'
    return
  }
  const scale = Math.min(1, 1280 / Math.max(video.videoWidth, video.videoHeight))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(video.videoWidth * scale)
  canvas.height = Math.round(video.videoHeight * scale)
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
  const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.92))
  stopCamera()
  if (!blob) {
    cameraError.value = '拍照失败，请重试。'
    return
  }
  emit('select', new File([blob], 'camera.jpg', { type: 'image/jpeg' }))
}

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  stopCamera()
  cameraError.value = ''
  emit('select', file)
}

onUnmounted(stopCamera)
</script>

<template>
  <div class="capture-box">
    <div v-if="cameraOpen" class="camera-stage">
      <div class="camera-viewport">
        <video
          ref="videoEl"
          class="camera-video"
          :class="{ mirrored: facingMode === 'user' }"
          autoplay
          playsinline
          muted
        />
        <div class="face-guide" aria-hidden="true"></div>
        <div v-if="cameraStarting" class="camera-loading">正在打开摄像头…</div>
      </div>
      <div class="camera-controls">
        <button type="button" class="camera-util" :disabled="cameraStarting" @click="stopCamera">
          <van-icon aria-hidden="true" name="cross" /> 关闭
        </button>
        <button type="button" class="camera-shutter" :disabled="cameraStarting" @click="captureFrame">
          <van-icon aria-hidden="true" name="photograph" /> 拍摄照片
        </button>
        <button type="button" class="camera-util" :disabled="cameraStarting" @click="flipCamera">
          <van-icon aria-hidden="true" name="exchange" /> 切换
        </button>
      </div>
    </div>

    <div v-else class="capture-picker" :class="{ 'has-photo': hasPhoto }">
      <div class="capture-buttons">
        <button type="button" class="capture-cam-btn" :disabled="disabled || preparing" @click="openCamera()">
          <van-icon aria-hidden="true" name="photograph" />
          <span>{{ preparing ? '正在整理…' : hasPhoto ? '重新拍照' : '摄像头拍照' }}</span>
        </button>
        <label class="capture-file-btn" :class="{ disabled: disabled || preparing }">
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            :aria-label="inputLabel"
            :disabled="disabled || preparing"
            @change="onFileChange"
          >
          <van-icon aria-hidden="true" name="photo-o" />
          <span>{{ hasPhoto ? '重选照片' : '从相册选择' }}</span>
        </label>
      </div>
      <small class="capture-hint">{{ hint }}</small>
    </div>

    <p v-if="cameraError" class="camera-error" role="alert">{{ cameraError }}</p>
    <img v-if="preview && !cameraOpen" class="preview" :src="preview" alt="待上传照片预览">
  </div>
</template>

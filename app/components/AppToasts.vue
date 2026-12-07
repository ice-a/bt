<script setup lang="ts">
import { translateText } from '~/utils/i18n'

const toasts = useToasts()
</script>

<template>
  <div class="toasts" aria-live="polite" aria-relevant="additions">
    <div v-for="t in toasts" :key="t.id" class="toast" :class="t.kind">
      <span class="mono small" :class="t.kind === 'err' ? 'err' : t.kind === 'ok' ? 'ok' : 'acc'">
        {{ t.kind === 'err' ? '✕' : t.kind === 'warn' ? '!' : t.kind === 'ok' ? '✓' : 'i' }}
      </span>
      <span>
        <strong style="font-weight: 600">{{ t.title }}</strong>
        <span v-if="t.detail" class="dim" style="display: block; margin-top: 2px; font-size: 12px">{{ t.detail }}</span>
      </span>
      <button type="button" class="toast-dismiss" :aria-label="translateText('关闭')" @click="dismissToast(t.id)">×</button>
    </div>
  </div>
</template>

<style scoped>
.toast-dismiss { align-self: center; flex-shrink: 0; margin-left: auto; display: grid; place-items: center; width: 44px; height: 44px; border: 0; border-radius: 9px; background: transparent; color: var(--fg-mute); font-size: 22px; }
.toast-dismiss:hover { background: var(--panel-2); color: var(--fg); }
</style>

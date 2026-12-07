<script setup lang="ts">
withDefaults(defineProps<{ words: { text: string; weight: number }[]; max?: number }>(), { max: 12 })
const emit = defineEmits<{ select: [keyword: string] }>()
</script>

<template>
  <section class="keywords" aria-labelledby="hot-keywords-heading">
    <div class="spread"><h2 id="hot-keywords-heading">热门搜索</h2><span class="small mute">点击关键词直接搜索</span></div>
    <div class="keyword-list">
      <button v-for="word in words.slice(0, max)" :key="word.text" type="button" @click="emit('select', word.text)">
        <AppIcon name="search" :size="14" />{{ word.text }}
      </button>
    </div>
  </section>
</template>

<style scoped>
.keywords { padding: 8px 2px; }
h2 { font-size: 14px; font-weight: 600; }
.keyword-list { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; }
button { display: inline-flex; align-items: center; gap: 7px; min-height: 44px; max-width: 100%; overflow-wrap: anywhere; text-align: left; padding: 9px 14px; border: 1px solid var(--line); border-radius: 11px; background: var(--panel); color: var(--fg-dim); font-size: 13px; transition: background .18s, color .18s; }
button:hover { background: var(--acc-soft); color: var(--acc); border-color: var(--acc-line); }
</style>

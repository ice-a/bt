<script setup lang="ts">
interface Episode { id: string; name: string; url: string }
interface PlaySource { id: string; name: string; episodes: Episode[] }
interface CmsItem { id: string; name: string; image: string | null; remarks: string | null; year: string | null; category: string | null; source: string; playSources: PlaySource[] }
interface SearchResponse { query: string; items: CmsItem[]; reports: { source: string; ok: boolean; count: number }[] }

const query = ref('')
const results = ref<CmsItem[]>([])
const reports = ref<SearchResponse['reports']>([])
const loading = ref(false)
const searched = ref(false)
const error = ref('')
const activeItem = ref<CmsItem | null>(null)
const activeSource = ref<PlaySource | null>(null)
const activeEpisode = ref<Episode | null>(null)
const video = ref<HTMLVideoElement | null>(null)
const playbackError = ref('')
let hls: import('hls.js').default | null = null
let requestId = 0

const readySources = computed(() => reports.value.filter((source) => source.ok).length)

async function search() {
  const term = query.value.trim()
  if (!term || loading.value) return
  const id = ++requestId
  loading.value = true
  searched.value = true
  error.value = ''
  results.value = []
  reports.value = []
  try {
    const response = await $fetch<SearchResponse>('/api/wallmuse/search', { query: { q: term } })
    if (id !== requestId) return
    results.value = response.items
    reports.value = response.reports
  } catch (cause) {
    if (id === requestId) error.value = cause instanceof Error ? cause.message : '搜索失败，请稍后重试。'
  } finally {
    if (id === requestId) loading.value = false
  }
}

function closePlayer() {
  hls?.destroy()
  hls = null
  if (video.value) {
    video.value.pause()
    video.value.removeAttribute('src')
    video.value.load()
  }
  activeItem.value = null
  activeSource.value = null
  activeEpisode.value = null
  playbackError.value = ''
}

async function play(item: CmsItem, source: PlaySource, episode: Episode) {
  closePlayer()
  activeItem.value = item
  activeSource.value = source
  activeEpisode.value = episode
  playbackError.value = ''
  await nextTick()
  const element = video.value
  if (!element) return
  if (/\.m3u8(?:$|[?#])/i.test(episode.url)) {
    if (element.canPlayType('application/vnd.apple.mpegurl')) {
      element.src = episode.url
    } else {
      try {
        const { default: Hls } = await import('hls.js')
        if (!Hls.isSupported()) {
          playbackError.value = '此浏览器不支持 HLS 播放。'
          return
        }
        hls = new Hls({ enableWorker: true, capLevelToPlayerSize: true })
        hls.attachMedia(element)
        hls.on(Hls.Events.MEDIA_ATTACHED, () => hls?.loadSource(episode.url))
        hls.on(Hls.Events.ERROR, (_event, data) => {
          if (data.fatal) playbackError.value = '视频加载失败。视频源可能已失效，或站点未允许跨域播放。'
        })
      } catch {
        playbackError.value = '播放器初始化失败，请刷新页面后重试。'
      }
    }
  } else {
    element.src = episode.url
  }
  void element.play().catch(() => {})
}

onBeforeUnmount(closePlayer)
</script>

<template>
  <section class="wallmuse panel rise" aria-labelledby="wallmuse-title">
    <div class="panel-hd wallmuse-heading">
      <div>
        <span class="wallmuse-eyebrow">WALLMUSE · CMS CATALOG</span>
        <h2 id="wallmuse-title">跨站片库</h2>
      </div>
      <span class="wallmuse-count mono">{{ results.length ? `${results.length} 条` : '40+ 个站点' }}</span>
    </div>
    <div class="panel-bd wallmuse-body">
      <form class="wallmuse-search" role="search" @submit.prevent="search">
        <AppIcon name="search" :size="20" />
        <label class="sr-only" for="wallmuse-query">搜索影视片名</label>
        <input id="wallmuse-query" v-model="query" class="input" placeholder="搜索片名、剧集或关键词" autocomplete="off" maxlength="80" />
        <button class="btn btn-primary" type="submit" :disabled="loading || !query.trim()">
          <span v-if="loading" class="spin" />
          {{ loading ? '搜索中' : '搜索片库' }}
        </button>
      </form>

      <div v-if="reports.length" class="wallmuse-reports" aria-live="polite">
        <span>{{ readySources }} / {{ reports.length }} 个源有响应</span>
        <div class="wallmuse-report-tags">
          <span v-for="source in reports" :key="source.source" class="tag" :class="source.ok ? 'ok' : 'err'" :title="source.ok ? `${source.count} 条结果` : '请求失败或超时'">{{ source.source }}</span>
        </div>
      </div>

      <p v-if="error" class="wallmuse-message err-text" role="alert">{{ error }}</p>
      <div v-else-if="loading" class="wallmuse-state" role="status">
        <span class="spin" />正在并行查询公开片库…
      </div>
      <div v-else-if="searched && !results.length" class="wallmuse-state">没有找到片名。可以换个关键词，或稍后重试。</div>
      <div v-else-if="!searched" class="wallmuse-state wallmuse-idle">
        <AppIcon name="sparkles" :size="18" /> 搜索各站点公开的 MacCMS 视频目录
      </div>

      <div v-if="results.length" class="wallmuse-results">
        <article v-for="item in results" :key="item.id" class="wallmuse-card">
          <div class="wallmuse-poster">
            <img v-if="item.image" :src="item.image" :alt="`${item.name} 海报`" loading="lazy" referrerpolicy="no-referrer" @error="($event.target as HTMLImageElement).hidden = true" />
            <span v-else class="wallmuse-poster-fallback"><AppIcon name="sparkles" :size="25" /></span>
            <span v-if="item.remarks" class="wallmuse-remarks">{{ item.remarks }}</span>
          </div>
          <div class="wallmuse-card-copy">
            <h3 :title="item.name">{{ item.name }}</h3>
            <p>{{ [item.year, item.category].filter(Boolean).join(' · ') || '影视资源' }}</p>
            <span class="wallmuse-source" :title="item.source">{{ item.source }}</span>
          </div>
          <div v-if="item.playSources.length" class="wallmuse-lines">
            <div v-for="source in item.playSources.slice(0, 2)" :key="source.id" class="wallmuse-line">
              <span class="wallmuse-line-name" :title="source.name">{{ source.name }}</span>
              <button v-for="episode in source.episodes.slice(0, 2)" :key="episode.id" class="wallmuse-episode" type="button" :title="episode.name" @click="play(item, source, episode)">{{ episode.name }}</button>
              <button v-if="source.episodes.length > 2" class="wallmuse-episode wallmuse-more" type="button" @click="play(item, source, source.episodes[2])">+{{ source.episodes.length - 2 }}</button>
            </div>
          </div>
          <p v-else class="wallmuse-unavailable">暂无可播放线路</p>
        </article>
      </div>
      <p class="wallmuse-footnote">片源来自配置文件中的公开 CMS 接口。播放地址由来源站点提供，可用性和跨域策略由来源站点决定。</p>
    </div>

    <Teleport to="body">
      <div v-if="activeEpisode" class="wallmuse-player-overlay" role="dialog" aria-modal="true" :aria-label="activeItem?.name || '视频播放器'" @click.self="closePlayer" @keydown.esc="closePlayer">
        <section class="wallmuse-player">
          <header class="wallmuse-player-head">
            <div><span>{{ activeSource?.name }}</span><h2>{{ activeItem?.name }} <small>{{ activeEpisode.name }}</small></h2></div>
            <button class="wallmuse-close" type="button" aria-label="关闭播放器" @click="closePlayer">×</button>
          </header>
          <video ref="video" class="wallmuse-video" controls autoplay playsinline :poster="activeItem?.image || undefined" />
          <p v-if="playbackError" class="wallmuse-player-error" role="alert">{{ playbackError }}</p>
          <div v-if="activeSource && activeSource.episodes.length > 1" class="wallmuse-episode-list">
            <button v-for="episode in activeSource.episodes" :key="episode.id" type="button" class="wallmuse-episode" :class="{ 'is-current': episode.id === activeEpisode.id }" @click="play(activeItem!, activeSource!, episode)">{{ episode.name }}</button>
          </div>
        </section>
      </div>
    </Teleport>
  </section>
</template>

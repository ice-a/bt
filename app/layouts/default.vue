<script setup lang="ts">
import { locale, setLocale, translateText, type Locale } from '~/utils/i18n'
import { p2pActive } from '~/utils/clientTorrent'

const route = useRoute()
const health = useHealth()
const wallmuseUnlocked = useState('wallmuse-unlocked', () => false)
const avatarClicks = ref(0)

function onAvatarClick() {
  avatarClicks.value += 1
  if (avatarClicks.value >= 5) {
    wallmuseUnlocked.value = true
    avatarClicks.value = 0
  }
}

const lang = computed<Locale>({
  get: () => locale.value,
  set: (v) => setLocale(v)
})

onMounted(() => {
  refreshHealth()
})

const mongoPill = computed(() => {
  if (!health.value) return { cls: '', text: '正在连接' }
  return health.value.mongo.ok
    ? { cls: 'on', text: '缓存已连接' }
    : { cls: 'off', text: '缓存未连接' }
})

async function logout() {
  await $fetch('/api/logout', { method: 'POST' }).catch(() => {})
  await navigateTo('/gate', { reload: true })
}
</script>

<template>
  <div class="shell">
    <a href="#main-content" class="skip-link">跳到主要内容</a>
    <header class="topbar">
      <div class="wrap topbar-in">
        <NuxtLink to="/" class="brand">
          <span class="brand-mark">BT</span>
          <span class="brand-copy">
            <span class="brand-name">Torrent</span>
            <span class="brand-sub">搜索与预览</span>
          </span>
        </NuxtLink>

        <nav class="nav" :aria-label="translateText('主导航')">
          <NuxtLink to="/" :class="{ active: route.path === '/' }" :aria-current="route.path === '/' ? 'page' : undefined"><AppIcon name="search" :size="18" />搜索</NuxtLink>
          <NuxtLink to="/history" :class="{ active: route.path === '/history' }" :aria-current="route.path === '/history' ? 'page' : undefined"><AppIcon name="history" :size="18" />历史</NuxtLink>
          <NuxtLink to="/favorites" :class="{ active: route.path === '/favorites' }" :aria-current="route.path === '/favorites' ? 'page' : undefined"><AppIcon name="bookmark" :size="18" />收藏夹</NuxtLink>
          <NuxtLink to="/settings" :class="{ active: route.path === '/settings' }" :aria-current="route.path === '/settings' ? 'page' : undefined"><AppIcon name="settings" :size="18" />设置</NuxtLink>
        </nav>

        <div class="topbar-right">
          <button class="avatar-trigger" type="button" :aria-label="avatarClicks >= 4 ? '再点击 1 次显示片库搜索' : '用户头像'" :title="avatarClicks >= 4 ? '再点击 1 次显示片库搜索' : '用户头像'" @click="onAvatarClick">
            <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="3.5" /><path d="M4.8 20c.7-3.6 3.2-5.5 7.2-5.5s6.5 1.9 7.2 5.5" /></svg>
            <span v-if="avatarClicks > 0" class="avatar-count">{{ avatarClicks }}</span>
          </button>
          <NuxtLink to="/settings" class="pill header-status" :class="mongoPill.cls">
            <i class="dot" />
            {{ mongoPill.text }}
          </NuxtLink>
          <button v-if="health?.authed" class="pill" type="button" @click="logout" title="退出登录">退出</button>
          <select class="pill lang-select" v-model="lang" title="Language" aria-label="Language">
            <option value="en">EN</option>
            <option value="zh">中文</option>
          </select>
        </div>
      </div>
    </header>

    <main id="main-content" class="grow wrap" tabindex="-1">
      <slot />
    </main>

    <footer class="footer">
      <div class="wrap spread">
        <span>只做解析与预览，直接获取磁力链</span>
        <div class="footer-status">
          <span>{{ health?.webTorrent ? '磁力解析就绪' : '磁力解析（缓存模式）' }}</span>
          <span :class="{ ok: p2pActive }">{{ p2pActive ? translateText('P2P 活动中') : translateText('P2P 空闲') }}</span>
        </div>
      </div>
    </footer>
  </div>
</template>

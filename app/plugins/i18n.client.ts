import { locale, translateDocument } from '~/utils/i18n'

export default defineNuxtPlugin((nuxtApp) => {
  useHead({ htmlAttrs: { lang: computed(() => locale.value === 'zh' ? 'zh-CN' : 'en') } })
  const applyLangAttr = () => {
    if (import.meta.client) {
      document.documentElement.lang = locale.value === 'zh' ? 'zh-CN' : 'en'
    }
  }

  const run = () => {
    translateDocument()
    applyLangAttr()
  }

  // Async page setup can outlive app:mounted; wait for hydration to finish.
  onNuxtReady(() => {
    try {
      const saved = localStorage.getItem('dsl-locale')
      if (saved === 'en' || saved === 'zh') locale.value = saved
    } catch {
      // Storage can be unavailable in restricted browser sessions.
    }
    run()
    let scheduled = false
    const schedule = () => {
      if (scheduled) return
      scheduled = true
      requestAnimationFrame(() => {
        scheduled = false
        translateDocument()
      })
    }
    const observer = new MutationObserver(schedule)
    observer.observe(document.body, { childList: true, subtree: true, characterData: true })

    // 路由切换
    const router = useRouter()
    router.afterEach(() => nextTick(schedule))

    // 语言切换时整体重翻
    watch(locale, () => {
      applyLangAttr()
      translateDocument()
    })
  })
})

import { searchCms } from '../../utils/wallmuse'

export default defineEventHandler(async (event) => {
  const query = String(getQuery(event).q || '').trim()
  const page = Math.max(1, Math.min(50, Number(getQuery(event).page) || 1))
  if (!query) throw createError({ statusCode: 400, statusMessage: '请输入片名或关键词' })
  if (query.length > 80) throw createError({ statusCode: 400, statusMessage: '关键词不能超过 80 个字符' })
  try {
    const result = await searchCms(query, page)
    return { query, ...result }
  } catch (error) {
    throw createError({
      statusCode: 503,
      statusMessage: error instanceof Error ? error.message : 'CMS 搜索暂不可用'
    })
  }
})

import { readFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { httpJson } from './http'

interface CmsSource { name: string; url: string }
interface CmsConfig { settings?: { cmsApis?: CmsSource[] } }

interface CmsVod {
  vod_id?: number | string
  vod_name?: string
  vod_pic?: string
  vod_remarks?: string
  vod_year?: string
  type_name?: string
  vod_play_from?: string
  vod_play_url?: string
}

export interface CmsEpisode { id: string; name: string; url: string }
export interface CmsPlaySource { id: string; name: string; episodes: CmsEpisode[] }
export interface CmsSearchResult {
  id: string
  name: string
  image: string | null
  remarks: string | null
  year: string | null
  category: string | null
  source: string
  playSources: CmsPlaySource[]
}

async function loadCmsSources(): Promise<CmsSource[]> {
  if (typeof process === 'undefined' || !process.versions?.node) return []
  const configPath = process.env.WALLMUSE_CONFIG || resolve(process.cwd(), 'wallmuse-sources.json')
  try {
    const config = JSON.parse(await readFile(configPath, 'utf8')) as CmsConfig
    return (config.settings?.cmsApis || []).filter(
      (source): source is CmsSource => !!source?.name?.trim() && /^https?:\/\//i.test(source.url)
    )
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') return []
    throw new Error(`无法读取 CMS 配置文件 ${configPath}`)
  }
}

function parseEpisodes(raw: string, sourceId: string): CmsEpisode[] {
  return raw.split('#').flatMap((entry, index) => {
    const divider = entry.indexOf('$')
    if (divider < 0) return []
    const name = entry.slice(0, divider).trim() || `第 ${index + 1} 集`
    const url = entry.slice(divider + 1).trim()
    if (!/^https?:\/\//i.test(url)) return []
    return [{ id: `${sourceId}-${index}`, name, url }]
  })
}

function parsePlaySources(fromValue: string | undefined, urlValue: string | undefined): CmsPlaySource[] {
  if (!fromValue || !urlValue) return []
  const names = fromValue.split('$$$')
  const lists = urlValue.split('$$$')
  return lists.flatMap((raw, index) => {
    const episodes = parseEpisodes(raw, `source-${index}`)
    return episodes.length ? [{ id: `source-${index}`, name: names[index]?.trim() || `线路 ${index + 1}`, episodes }] : []
  })
}

function cmsEndpoint(base: string): string {
  const url = new URL(base)
  const path = url.pathname.replace(/\/+$/, '').replace(/\/{2,}/g, '/')
  url.pathname = path.endsWith('/provide/vod') || path.endsWith('/api.php') ? path : `${path}/api.php`
  url.search = ''
  return url.toString()
}

export async function searchCms(query: string, page = 1): Promise<{ items: CmsSearchResult[]; reports: { source: string; ok: boolean; count: number }[] }> {
  const cmsSources = await loadCmsSources()
  if (!cmsSources.length) throw new Error('未找到可用的 CMS 配置，请将 wallmuse-sources.json 放到服务目录，或设置 WALLMUSE_CONFIG。')
  const reports: { items: CmsSearchResult[]; report: { source: string; ok: boolean; count: number } }[] = []
  for (let start = 0; start < cmsSources.length; start += 12) {
    const batch = cmsSources.slice(start, start + 12)
    reports.push(...await Promise.all(batch.map(async (source) => {
      try {
        const url = new URL(cmsEndpoint(source.url))
        url.searchParams.set('ac', 'detail')
        url.searchParams.set('wd', query)
        url.searchParams.set('pg', String(page))
        url.searchParams.set('limit', '20')
        const result = await httpJson<{ list?: CmsVod[] }>(url.toString(), { timeoutMs: 5000, headers: { accept: 'application/json' } })
        const rows = Array.isArray(result.list) ? result.list : []
        const items = rows.flatMap((row): CmsSearchResult[] => {
          if (row.vod_id === undefined || !row.vod_name?.trim()) return []
          const playSources = parsePlaySources(row.vod_play_from, row.vod_play_url)
          return [{
            id: `${encodeURIComponent(source.name)}:${row.vod_id}`,
            name: row.vod_name.trim(),
            image: row.vod_pic || null,
            remarks: row.vod_remarks || null,
            year: row.vod_year || null,
            category: row.type_name || null,
            source: source.name,
            playSources
          }]
        })
        return { items, report: { source: source.name, ok: true, count: items.length } }
      } catch {
        return { items: [] as CmsSearchResult[], report: { source: source.name, ok: false, count: 0 } }
      }
    })))
  }
  return { items: reports.flatMap((result) => result.items).slice(0, 120), reports: reports.map((result) => result.report) }
}

import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type { ActionResult, EntryRow, OverviewResult, PageResult } from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

/** 生成一次性请求号：同一请求号重投时后端返回原回执，不会重复写入。 */
function newRequestKey(key: string, scope: string): string {
  return `${key}-${scope}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
  requestKey?: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values, request_key: requestKey ?? newRequestKey(key, 'create') }),
  })
  return await response.json()
}

/** 补录尚未填写的业务字段；状态仍由动作接口流转。 */
export async function updateEntry(
  key: string,
  id: number,
  values: Record<string, string>,
  expectedVersion?: number,
  requestKey?: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}`, {
    method: 'PUT',
    body: JSON.stringify({
      values,
      request_key: requestKey ?? newRequestKey(key, `${id}-update`),
      expected_version: expectedVersion ?? null,
    }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
  expectedVersion?: number,
  requestKey?: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({
      action,
      request_key: requestKey ?? newRequestKey(key, `${id}-${action}`),
      expected_version: expectedVersion ?? null,
    }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

export async function loadSnapshot(key: string): Promise<Record<string, unknown>> {
  const response = await request(`/api/${key}/snapshot`)
  if (!response.ok) throw new Error('业务快照读取失败')
  return await response.json()
}

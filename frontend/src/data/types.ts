/** 工作台的记录、分页结果与操作回执。 */

export type TraceStep = {
  action: string
  from: string
  to: string
}

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  _version?: number
  _trace?: TraceStep[]
  [field: string]: string | number | boolean | TraceStep[] | undefined
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
  entry?: EntryRow | null
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}

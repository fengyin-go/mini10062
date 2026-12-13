import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

import {
  createEntry,
  downloadEntries,
  listEntries,
  loadSnapshot,
  moduleMeta,
  runAction as applyAction,
  updateEntry,
} from '@/api/backend-service'
import type { EntryRow } from '@/data/types'

function formatCell(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (Array.isArray(value)) return `${value.length} 条`
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export default function WorkbenchView({ moduleKey }: { moduleKey: string }) {
  const meta = moduleMeta(moduleKey)
  const [rows, setRows] = useState<EntryRow[]>([])
  const [total, setTotal] = useState(0)
  const [errorMessage, setErrorMessage] = useState('')
  const [notice, setNotice] = useState('')
  const [filters, setFilters] = useState<Record<string, string>>({})
  const [showCreate, setShowCreate] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [editingVersion, setEditingVersion] = useState<number | undefined>(undefined)
  const [creating, setCreating] = useState(false)
  const [createValues, setCreateValues] = useState<Record<string, string>>({})
  const [snapshot, setSnapshot] = useState<Record<string, unknown> | null>(null)
  const filterFields = useMemo(() => meta.fields.slice(0, 3), [meta])
  const stats = useMemo(() => [
    { label: meta.metrics[0], value: total },
    { label: meta.metrics[1], value: rows.filter((row) => row.status === meta.statuses[1]).length },
    {
      label: meta.metrics[2],
      value: rows.filter((row) => row.status === (meta.statuses.includes('已确认') ? '已确认' : meta.statuses[meta.statuses.length - 1])).length,
    },
  ], [meta, rows, total])

  const requestNumber = useRef(0)
  const reload = useCallback(async () => {
    const current = ++requestNumber.current
    setErrorMessage('')
    try {
      const payload = await listEntries(meta.key, filters)
      if (current !== requestNumber.current) return
      setRows(payload.items)
      setTotal(payload.total)
      setSnapshot(await loadSnapshot(meta.key))
    } catch (error) {
      if (current === requestNumber.current) setErrorMessage(error instanceof Error ? error.message : '业务列表读取失败')
    }
  }, [filters, meta.key])

  useEffect(() => {
    void reload()
  }, [reload])

  function openCreate() {
    setCreateValues(Object.fromEntries(meta.fields.map((field) => [field, ''])))
    setEditingId(null)
    setEditingVersion(undefined)
    setErrorMessage('')
    setNotice('')
    setShowCreate(true)
  }

  function openEdit(row: EntryRow) {
    setCreateValues(Object.fromEntries(meta.fields.map((field) => [field, String(row[field] ?? '')])))
    setEditingId(Number(row.id))
    setEditingVersion(row._version)
    setErrorMessage('')
    setNotice('')
    setShowCreate(true)
  }

  async function submitCreate(event: React.FormEvent) {
    event.preventDefault()
    setCreating(true)
    setErrorMessage('')
    try {
      const result = editingId === null
        ? await createEntry(meta.key, createValues)
        : await updateEntry(meta.key, editingId, createValues, editingVersion)
      if (!result.ok) throw new Error(result.message)
      setShowCreate(false)
      setNotice(result.message)
      await reload()
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : '登记失败')
    } finally {
      setCreating(false)
    }
  }

  async function runAction(action: string, row: EntryRow) {
    setErrorMessage('')
    setNotice('')
    try {
      // 带上读取时的版本号：别人先一步改过这条记录时后端会拒绝，避免覆盖他人结论。
      const result = await applyAction(meta.key, Number(row.id), action, row._version)
      if (!result.ok) throw new Error(result.message)
      setNotice(result.message)
      await reload()
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : '操作失败')
      await reload()
    }
  }

  async function exportRows() {
    try {
      await downloadEntries(meta.key, filters)
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : '导出失败')
    }
  }

  const snapshotEntries = useMemo(
    () => Object.entries(snapshot ?? {}).filter(([key]) => key !== 'module' && key !== 'entity' && key !== 'artifact'),
    [snapshot],
  )

  return (
    <section className="page" data-module={meta.key}>
      <header className="page-head">
        <div>
          <h2>{meta.name}</h2>
          <p className="page-desc">{meta.desc}</p>
        </div>
        <div className="page-actions">
          <button className="btn primary" data-testid="open-create" type="button" onClick={openCreate}>
            登记{meta.entity}
          </button>
          <button className="btn" data-testid="export" type="button" onClick={() => void exportRows()}>
            导出{meta.name}清单
          </button>
        </div>
      </header>

      <div className="stat-row">
        {stats.map((item) => (
          <article key={item.label} className="stat-card">
            <span className="stat-label">{item.label}</span>
            <strong className="stat-value">{item.value}</strong>
          </article>
        ))}
      </div>

      {snapshotEntries.length > 0 && (
        <div className="snapshot-bar" data-testid="snapshot">
          {snapshotEntries.map(([key, value]) => (
            <span key={key} className="snapshot-item">
              {key}：{formatCell(value)}
            </span>
          ))}
        </div>
      )}

      <form className="filter-bar" onSubmit={(event) => { event.preventDefault(); void reload() }}>
        {filterFields.map((field) => (
          <label key={field} className="filter-item">
            <span>{field}</span>
            <input
              data-testid={`filter-${field}`}
              value={filters[field] ?? ''}
              placeholder={`按${field}检索`}
              onChange={(event) => setFilters({ ...filters, [field]: event.target.value })}
            />
          </label>
        ))}
        <button className="btn" data-testid="query" type="submit">查询</button>
        <button
          className="btn ghost"
          data-testid="reset"
          type="button"
          onClick={() => setFilters({})}
        >
          重置条件
        </button>
      </form>

      <div className="table-scroll"><table className="data-table">
        <thead>
          <tr>
            {meta.fields.map((column) => <th key={column}>{column}</th>)}
            <th>当前状态</th>
            <th>版本</th>
            <th>最近一步</th>
            <th>可执行动作</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const trace = row._trace ?? []
            const last = trace.length ? trace[trace.length - 1] : null
            return (
              <tr key={String(row.id)} data-testid={`row-${row.id}`} data-status={String(row.status)}>
                {meta.fields.map((column) => <td key={column}>{formatCell(row[column])}</td>)}
                <td>{row.status}</td>
                <td>{row._version ?? 1}</td>
                <td>{last ? `${last.action}：${last.from || '—'} → ${last.to}` : '—'}</td>
                <td className="row-actions">
                  <button
                    className="link"
                    type="button"
                    data-testid={`edit-${row.id}`}
                    onClick={() => openEdit(row)}
                  >
                    补录字段
                  </button>
                  {meta.actions.map((action) => (
                    <button
                      key={action}
                      className="link"
                      type="button"
                      data-testid={`action-${row.id}-${action}`}
                      onClick={() => void runAction(action, row)}
                    >
                      {action}
                    </button>
                  ))}
                </td>
              </tr>
            )
          })}
          {!rows.length && (
            <tr>
              <td className="empty-state" colSpan={meta.fields.length + 4}>
                暂无{meta.name}数据，可先登记{meta.entity}
              </td>
            </tr>
          )}
        </tbody>
      </table></div>

      {showCreate && (
        <div className="modal-backdrop" data-testid="create-modal">
          <form className="modal" onSubmit={(event) => void submitCreate(event)}>
            <h3>{editingId === null ? `登记${meta.entity}` : `补录${meta.entity}字段`}</h3>
            {meta.fields.map((field) => (
              <label key={field} className="create-field">
                <span>{field}</span>
                <input
                  data-testid={`create-${field}`}
                  value={createValues[field] ?? ''}
                  onChange={(event) => setCreateValues({ ...createValues, [field]: event.target.value })}
                  required={editingId === null && meta.fields.slice(0, 3).includes(field)}
                />
              </label>
            ))}
            <div className="page-actions">
              <button className="btn" type="button" onClick={() => setShowCreate(false)}>取消</button>
              <button className="btn primary" data-testid="submit-create" type="submit" disabled={creating}>
                {creating ? '提交中…' : editingId === null ? '确认登记' : '确认补录'}
              </button>
            </div>
          </form>
        </div>
      )}

      <footer className="page-foot">
        <span>共 {total} 条{meta.name}记录</span>
        {notice && <span className="notice-text" data-testid="notice">{notice}</span>}
        {errorMessage && <span className="error-text" data-testid="error">{errorMessage}</span>}
      </footer>
    </section>
  )
}

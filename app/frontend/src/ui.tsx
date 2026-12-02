import {
  type ColumnDef, createSortedRowModel, rowSortingFeature, tableFeatures, useTable,
} from '@tanstack/react-table'
import { ArrowDown, ArrowUp, ChevronRight, ChevronsUpDown, CircleAlert } from 'lucide-react'
import { type KeyboardEvent, type ReactNode, useId, useMemo } from 'react'
import { formatSql } from './format'

export function Page({ title, intro, children }: { title: string; intro: ReactNode; children: ReactNode }) {
  return (
    <div className="page">
      <title>{`${title} · F1 race telemetry database`}</title>
      <header className="page-head">
        <h1>{title}</h1>
        <p>{intro}</p>
      </header>
      {children}
    </div>
  )
}

type CardProps = { title?: ReactNode; note?: ReactNode; actions?: ReactNode; flush?: boolean; children: ReactNode }

export function Card({ title, note, actions, flush, children }: CardProps) {
  return (
    <section className={flush ? 'card flush' : 'card'}>
      {(title || actions) && (
        <div className="card-head">
          <div>
            {title && <h2>{title}</h2>}
            {note && <p>{note}</p>}
          </div>
          {actions && <div className="actions">{actions}</div>}
        </div>
      )}
      {children}
    </section>
  )
}

/** A card that starts closed, for detail most visitors don't need. */
export const Fold = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="card flush fold">
    <summary><ChevronRight size={16} aria-hidden /><h2>{title}</h2></summary>
    <div>{children}</div>
  </details>
)

export type Tone = 'neutral' | 'info' | 'success' | 'warning' | 'critical'

export const Badge = ({ tone = 'neutral', children }: { tone?: Tone; children: ReactNode }) => (
  <span className={`badge ${tone}`}>{children}</span>
)

type ButtonProps = {
  primary?: boolean; disabled?: boolean; pressed?: boolean; onClick: () => void; children: ReactNode
}
export const Button = ({ primary, pressed, children, ...rest }: ButtonProps) => (
  <button type="button" className={primary ? 'button primary' : 'button'} aria-expanded={pressed} {...rest}>
    {children}
  </button>
)

export function Select<T extends string | number>({ label, value, options, onChange, swatch }: {
  label: string; value: T | undefined; options: { value: T; label: string; disabled?: boolean }[]
  onChange: (value: T) => void; swatch?: string
}) {
  const id = useId()
  return (
    <div className="field">
      <label htmlFor={id}>{swatch && <i className="key" style={{ background: swatch }} />}{label}</label>
      <select id={id} value={value ?? ''} onChange={(e) => {
        const picked = options.find((o) => String(o.value) === e.target.value)
        if (picked) onChange(picked.value)
      }}>
        {options.map((o) => <option key={o.value} value={o.value} disabled={o.disabled}>{o.label}</option>)}
      </select>
    </div>
  )
}

/** A short row of mutually exclusive choices. */
export function Segmented<T extends string>({ label, value, options, onChange }: {
  label: string; value: T; options: { value: T; label: string }[]; onChange: (value: T) => void
}) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.value} type="button" aria-pressed={o.value === value} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  )
}

export const Stats = ({ items }: { items: { label: string; value: ReactNode; detail?: ReactNode }[] }) => (
  <dl className="stats">
    {items.map((s) => (
      <div key={s.label}>
        <dt>{s.label}</dt>
        <dd>{s.value}</dd>
        {s.detail && <dd className="detail">{s.detail}</dd>}
      </div>
    ))}
  </dl>
)

export const Failed = ({ error }: { error: Error }) => (
  <div className="banner critical" role="alert"><CircleAlert size={18} aria-hidden /><p>{error.message}</p></div>
)

export const Loading = ({ height = 120 }: { height?: number }) => (
  <div className="loading" style={{ height }} role="status"><span className="sr">Loading</span></div>
)

const KEYWORDS = new RegExp(`(--[^\\n]*|'[^']*')|\\b(${[
  'SELECT', 'FROM', 'WHERE', 'JOIN', 'LEFT', 'CROSS', 'LATERAL', 'USING', 'ON', 'AND', 'OR', 'IN', 'IS', 'NOT',
  'NULL', 'AS', 'GROUP', 'ORDER', 'PARTITION', 'BY', 'LIMIT', 'WINDOW', 'OVER', 'ROWS', 'BETWEEN', 'PRECEDING',
  'CURRENT', 'ROW', 'EXISTS', 'DESC', 'CREATE', 'INDEX', 'WITH', 'SET', 'DROP', 'TABLE', 'IF', 'RESET',
].join('|')})\\b`, 'g')

export function Sql({ children }: { children: string }) {
  const parts: ReactNode[] = []
  const text = formatSql(children)
  let last = 0
  for (const m of text.matchAll(KEYWORDS)) {
    parts.push(text.slice(last, m.index), m[1] ? <i key={m.index}>{m[1]}</i> : <b key={m.index}>{m[2]}</b>)
    last = m.index + m[0].length
  }
  return <pre className="sql"><code>{parts}{text.slice(last)}</code></pre>
}

// ---- table ----------------------------------------------------------------

const features = tableFeatures({ rowSortingFeature, sortedRowModel: createSortedRowModel() })

export type Column<T> = {
  id: string; header: string
  value: (row: T) => string | number | null      // what the column sorts by
  cell?: (row: T) => ReactNode                   // what it shows, if different
  numeric?: boolean
}

export function DataTable<T extends object>({ rows, columns, label, onRowClick, selected, maxHeight }: {
  rows: T[]; columns: Column<T>[]; label: string; maxHeight?: number
  onRowClick?: (row: T) => void; selected?: (row: T) => boolean
}) {
  const defs = useMemo(() => columns.map((c): ColumnDef<typeof features, T> => ({
    id: c.id, header: c.header, accessorFn: (row) => c.value(row) ?? undefined, sortUndefined: 'last',
    sortFn: (a, b, id) => {
      const [x, y] = [a.getValue<string | number>(id), b.getValue<string | number>(id)]
      return typeof x === 'string' ? x.localeCompare(String(y)) : x - Number(y)
    },
  })), [columns])
  const table = useTable({ features, columns: defs, data: rows })
  const byId = new Map(columns.map((c) => [c.id, c]))

  return (
    <div className="table-wrap" style={{ maxHeight }} tabIndex={0} role="region" aria-label={label}>
      <table>
        <thead>
          {table.getHeaderGroups().map((group) => (
            <tr key={group.id}>
              {group.headers.map(({ column }) => {
                const sorted = column.getIsSorted()
                const Icon = sorted === 'asc' ? ArrowUp : sorted === 'desc' ? ArrowDown : ChevronsUpDown
                return (
                  <th key={column.id} className={byId.get(column.id)!.numeric ? 'num' : undefined}
                    aria-sort={sorted === 'asc' ? 'ascending' : sorted === 'desc' ? 'descending' : undefined}>
                    <button type="button" onClick={column.getToggleSortingHandler()} data-sorted={!!sorted}>
                      {byId.get(column.id)!.header}<Icon size={12} aria-hidden />
                    </button>
                  </th>
                )
              })}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((row) => (
            <tr key={row.id} data-selected={selected?.(row.original)}
              {...(onRowClick && {
                className: 'clickable', tabIndex: 0, onClick: () => onRowClick(row.original),
                onKeyDown: (e: KeyboardEvent) => e.key === 'Enter' && onRowClick(row.original),
              })}>
              {columns.map((c) => (
                <td key={c.id} className={c.numeric ? 'num' : undefined}>
                  {c.cell ? c.cell(row.original) : c.value(row.original) ?? '–'}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Raw result rows, exactly as the query returned them. */
export function RawRows({ columns, rows, label }: { columns: string[]; rows: unknown[][]; label: string }) {
  const show = (v: unknown) => (v === null ? 'NULL' : typeof v === 'number' ? String(+v.toFixed(3)) : String(v))
  return (
    <div className="table-wrap" style={{ maxHeight: 260 }} tabIndex={0} role="region" aria-label={label}>
      <table>
        <thead><tr>{columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => <tr key={i}>{r.map((v, j) => <td key={j} className="raw">{show(v)}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  )
}

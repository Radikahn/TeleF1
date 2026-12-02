import { useQuery } from '@tanstack/react-query'
import { useNavigate, useSearch } from '@tanstack/react-router'
import { schemaQuery, type Table } from '../api'
import { bytes, int, short } from '../format'
import { Badge, Card, Failed, Loading, Page, Sql } from '../ui'

// Diagram layout: entities on the outside, the tables that refer to them in the middle.
const W = 184
const H = 44
const COLUMNS = [0, 252, 504, 776]
const PLACE: Record<string, [column: number, y: number]> = {
  circuits: [0, 140], seasons: [0, 220],
  session: [1, 10], races: [1, 180],
  telemetry_sample: [2, 10], laptimes: [2, 70], pitstops: [2, 130], driverstandings: [2, 190], qualifying: [2, 250],
  results: [2, 310], sprintresults: [2, 370], constructorstandings: [2, 430], constructorresults: [2, 490],
  drivers: [3, 100], constructors: [3, 340], status: [3, 450],
}
const SIZE = { w: COLUMNS[3]! + W, h: 490 + H + 10 }

export function SchemaPage() {
  const search = useSearch({ from: '/schema' })
  const navigate = useNavigate({ from: '/schema' })
  const { data, error } = useQuery(schemaQuery)
  const table = data?.tables.find((t) => t.name === search.table) ?? data?.tables.find((t) => t.name === 'telemetry_sample')
  const select = (name: string) => navigate({ search: { table: name }, replace: true, resetScroll: false })

  return (
    <Page title="Schema" intro="Read live from PostgreSQL. This project added session and telemetry_sample.">
      {error ? <Failed error={error} /> : !data || !table ? <Loading height={560} /> : (
        <>
          <Card title="Entity-relationship diagram" note="Select a table for details. The fork marks the many side.">
            <Diagram tables={data.tables} selected={table.name} onSelect={select} />
          </Card>
          <Details table={table} tables={data.tables} />
        </>
      )}
    </Page>
  )
}

function Diagram({ tables, selected, onSelect }: { tables: Table[]; selected: string; onSelect: (name: string) => void }) {
  const placed = tables.filter((t) => PLACE[t.name])
  const links = placed.flatMap((t) =>
    t.constraints.filter((c) => c.type === 'f' && PLACE[c.target]).map((c) => ({ from: t.name, to: c.target })))
  const on = (l: { from: string; to: string }) => l.from === selected || l.to === selected
  const near = new Set([selected, ...links.filter(on).flatMap((l) => [l.from, l.to])])
  const at = (name: string) => ({ x: COLUMNS[PLACE[name]![0]]!, y: PLACE[name]![1] })

  const path = ({ from, to }: { from: string; to: string }) => {
    const [f, t] = [at(from), at(to)]
    if (f.x === t.x) {
      const x = f.x + W / 2
      const y = f.y + H
      return `M${x},${y + 10}L${x},${t.y} M${x - 6},${y}L${x},${y + 10}L${x + 6},${y} M${x - 6},${t.y - 7}h12`
    }
    const dir = t.x > f.x ? 1 : -1
    const [x1, x2] = dir > 0 ? [f.x + W, t.x] : [f.x, t.x + W]
    const [y1, y2] = [f.y + H / 2, t.y + H / 2]
    const mid = (x1 + x2) / 2
    return `M${x1 + 10 * dir},${y1}C${mid},${y1} ${mid},${y2} ${x2},${y2}`
      + ` M${x1},${y1 - 6}L${x1 + 10 * dir},${y1}L${x1},${y1 + 6} M${x2 - 7 * dir},${y2 - 6}v12`
  }

  return (
    <div className="er">
      <svg viewBox={`-2 0 ${SIZE.w + 4} ${SIZE.h}`} role="group" aria-label="Tables and foreign keys">
        {[...links].sort((x, y) => Number(on(x)) - Number(on(y))).map((l) => (
          <path key={`${l.from}-${l.to}`} d={path(l)} data-on={on(l)} />
        ))}
        {placed.map((t) => (
          <g key={t.name} transform={`translate(${at(t.name).x},${at(t.name).y})`} role="button" tabIndex={0}
            aria-pressed={t.name === selected} data-near={near.has(t.name)}
            onClick={() => onSelect(t.name)}
            onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(t.name) } }}>
            <rect width={W} height={H} rx={8} />
            <text className="name" x={12} y={19}>{t.name}</text>
            <text className="rows" x={12} y={35}>{t.rows >= 1e6 ? short(t.rows) : int(t.rows)} rows</text>
          </g>
        ))}
      </svg>
    </div>
  )
}

function Details({ table: t, tables }: { table: Table; tables: Table[] }) {
  const pk = t.constraints.find((c) => c.type === 'p')?.columns ?? []
  const target = (column: string) => t.constraints.find((c) => c.type === 'f' && c.columns.includes(column))?.target
  const rules = t.constraints.filter((c) => c.type === 'c' || c.type === 'u')
  const usedBy = tables.filter((x) => x.constraints.some((c) => c.type === 'f' && c.target === t.name)).map((x) => x.name)

  return (
    <div className="columns even">
      <Card title={t.name} note={`${int(t.rows)} rows, ${bytes(t.heap_bytes)} of data, ${bytes(t.index_bytes)} of indexes`} flush>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Column</th><th>Type</th><th>Key</th></tr></thead>
            <tbody>
              {t.columns.map((c) => (
                <tr key={c.name}>
                  <td>{c.name}</td>
                  <td className="muted">{c.type.replace('character varying', 'varchar').replace('timestamp with time zone', 'timestamptz')}{!c.not_null && ', nullable'}</td>
                  <td>
                    <div className="tags">
                      {pk.includes(c.name) && <Badge tone="info">Primary key</Badge>}
                      {target(c.name) && <Badge>→ {target(c.name)}</Badge>}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <div className="stack">
        <Card title="Indexes">
          {t.indexes.map((i) => (
            <div key={i.name} className="def">
              <p>{i.name} <span className="muted">{bytes(i.bytes)}</span></p>
              <Sql>{i.definition.replace('public.', '')}</Sql>
            </div>
          ))}
        </Card>
        {rules.length > 0 && (
          <Card title="Checks and unique constraints">
            <ul className="rules">{rules.map((c) => <li key={c.name}><code>{c.definition}</code></li>)}</ul>
          </Card>
        )}
        {usedBy.length > 0 && <Card title="Referenced by"><p className="tags">{usedBy.map((n) => <Badge key={n}>{n}</Badge>)}</p></Card>}
      </div>
    </div>
  )
}

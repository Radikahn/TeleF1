import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { type Experiment, experimentsQuery, schemaQuery } from '../api'
import { EXPERIMENTS } from '../content'
import { bytes, int, ms, short } from '../format'
import { Badge, Card, Failed, Loading, Page, Stats } from '../ui'

type Figure = { label: string; value: string }

/** The two recorded numbers that carry each experiment. */
function figures(all: Experiment[]): Record<string, [Figure, Figure]> {
  const get = (id: string) => all.find((e) => e.id === id)!
  const run = (id: string, config: number, query: number) => {
    const e = get(id)
    return e.results.find((r) => r.config === e.configs[config]!.name && r.query === e.queries[query]!.name)!
  }
  const size = (id: string, method: string) => bytes(get(id).indexes.find((i) => i.method === method)!.size_bytes)
  return {
    X1: [{ label: 'Primary key only', value: ms(run('X1', 0, 0).exec_median_ms) },
         { label: 'Index on driverid', value: ms(run('X1', 1, 0).exec_median_ms) }],
    X2: [{ label: 'Hash index', value: size('X2', 'hash') }, { label: 'B+-tree', value: size('X2', 'btree') }],
    X3: [{ label: 'B+-tree', value: size('X3', 'btree') }, { label: 'BRIN', value: size('X3', 'brin') }],
    X4: [{ label: 'BRIN, time order', value: ms(run('X3', 2, 0).exec_median_ms) },
         { label: 'BRIN, shuffled', value: ms(run('X4', 3, 0).exec_median_ms) }],
    X5: [{ label: 'Scan and sort', value: `${int(run('X5', 0, 0).pages)} pages` },
         { label: 'Index-only scan', value: `${int(run('X5', 3, 0).pages)} pages` }],
  }
}

export function Overview() {
  const db = useQuery(schemaQuery)
  const recorded = useQuery(experimentsQuery)
  const rows = (name: string) => db.data?.tables.find((t) => t.name === name)?.rows ?? 0
  const numbers = recorded.data && figures(recorded.data.experiments)

  return (
    <Page title="Overview"
      intro="Formula 1 data in PostgreSQL, used to measure how indexes change the work a query does.">
      {db.error ? <Failed error={db.error} /> : !db.data ? <Loading height={92} /> : (
        <Card><Stats items={[
          { label: 'Telemetry samples', value: short(rows('telemetry_sample')), detail: '2023 season' },
          { label: 'Lap times', value: int(rows('laptimes')), detail: '1996 to 2023' },
          { label: 'Races', value: int(rows('races')), detail: '1950 to 2023' },
          { label: 'Database size', value: bytes(db.data.database_bytes), detail: `${db.data.tables.length} tables` },
        ]} /></Card>
      )}

      <Card title="Experiments" flush>
        {recorded.error ? <Failed error={recorded.error} /> : !numbers ? <Loading height={360} /> : (
          <ul className="findings">
            {Object.entries(EXPERIMENTS).map(([id, e]) => (
              <li key={id}>
                <Link to="/experiments" search={{ id }}>
                  <div>
                    <h3><Badge>{id}</Badge>{e.question}</h3>
                    <p>{e.finding}</p>
                  </div>
                  <dl>
                    {numbers[id]!.map((f) => <div key={f.label}><dt>{f.label}</dt><dd>{f.value}</dd></div>)}
                  </dl>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <p className="caption">
        Races, lap times and pit stops are real, from the Ergast database. Car telemetry is generated from the real lap times.
      </p>
    </Page>
  )
}

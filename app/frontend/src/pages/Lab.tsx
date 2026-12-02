import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearch } from '@tanstack/react-router'
import { Play } from 'lucide-react'
import { useMemo, useState } from 'react'
import { type Config, experimentsQuery, type LabRun, type LabStyle, labQuery, type NamedSql, post } from '../api'
import { Bars, BarLegend, toneOf } from '../Bars'
import { STYLES } from '../content'
import { bytes, int, ms } from '../format'
import { PlanTree } from '../PlanTree'
import { Button, Card, type Column, DataTable, Failed, Loading, Page, RawRows, Segmented, Sql } from '../ui'

export function Lab() {
  const search = useSearch({ from: '/queries' })
  const navigate = useNavigate({ from: '/queries' })
  const { data, error } = useQuery(labQuery)
  const style = data?.find((s) => s.id === search.style) ?? data?.[0]
  const query = style?.queries.find((q) => q.name === search.query) ?? style?.queries[0]

  return (
    <Page title="Query lab" intro="Run a query live under different indexes and compare.">
      {error ? <Failed error={error} /> : !data || !style || !query ? <Loading height={480} /> : (
        <>
          <Segmented label="Kind of query" value={style.id} options={data.map((s) => ({ value: s.id, label: s.name }))}
            onChange={(id) => navigate({ search: { style: id }, resetScroll: false })} />
          <Bench key={`${style.id}/${query.name}`} style={style} query={query}
            onQuery={(name) => navigate({ search: { style: style.id, query: name }, resetScroll: false })} />
        </>
      )}
    </Page>
  )
}

type Row = Config & { run?: LabRun; running: boolean; recorded?: number }

function Bench({ style, query, onQuery }: { style: LabStyle; query: NamedSql; onQuery: (name: string) => void }) {
  const [runs, setRuns] = useState<Record<string, LabRun>>({})
  const [current, setCurrent] = useState<string>()
  const [shown, setShown] = useState(style.configs[0]!.name)
  const recorded = useQuery({ ...experimentsQuery, enabled: !!style.experiment })

  // one configuration at a time, so the runs don't compete and each result appears as it lands
  const all = useMutation({
    mutationFn: async () => {
      setRuns({})
      for (const c of style.configs) {
        setCurrent(c.name)
        const run = await post<LabRun>('lab/run', { style: style.id, config: c.name, query: query.name })
        setRuns((done) => ({ ...done, [c.name]: run }))
      }
    },
    onSettled: () => setCurrent(undefined),
  })

  const rows = useMemo<Row[]>(() => {
    const known = recorded.data?.experiments.find((e) => e.id === style.experiment)?.results
    return style.configs.map((c) => ({
      ...c, run: runs[c.name], running: current === c.name,
      recorded: known?.find((r) => r.config === c.name && r.query === query.name)?.exec_median_ms,
    }))
  }, [style, query, runs, current, recorded.data])

  const columns = useMemo(() => COLUMNS.filter((c) => c.id !== 'recorded' || style.experiment), [style])
  const done = rows.filter((r) => r.run)
  const selected = runs[shown]
  const config = style.configs.find((c) => c.name === shown)!

  return (
    <>
      <Card title="Query" note={STYLES[style.id]} actions={
        <Button primary onClick={() => all.mutate()} disabled={all.isPending}>
          <Play size={14} aria-hidden />{all.isPending ? 'Running' : `Run ${style.configs.length} configurations`}
        </Button>
      }>
        {style.queries.length > 1 && (
          <Segmented label="Query" value={query.name} onChange={onQuery}
            options={style.queries.map((q) => ({ value: q.name, label: q.name }))} />
        )}
        <Sql>{query.sql}</Sql>
      </Card>

      {all.error && <Failed error={all.error} />}

      <Card title="Configurations" flush
        note="Each index is built for the run, then rolled back.">
        <DataTable label="Configurations" rows={rows} columns={columns} />
      </Card>

      {done.length > 0 && (
        <>
          <div className="columns even">
            <Card title="Execution time" note="Median of five runs">
              <BarLegend tones={rows.map(toneOf)} />
              <Bars format={ms} bars={done.map((r) => ({ label: r.name, value: r.run!.exec_ms, tone: toneOf(r) }))} />
            </Card>
            <Card title="Pages read" note="8 kB each">
              <BarLegend tones={rows.map(toneOf)} />
              <Bars format={int} bars={done.map((r) => ({ label: r.name, value: r.run!.pages, tone: toneOf(r) }))} />
            </Card>
          </div>

          <Card title="Execution plan">
            <Segmented label="Configuration" value={shown} onChange={setShown}
              options={done.map((r) => ({ value: r.name, label: r.name }))} />
            {[...config.ddl, ...config.settings].length > 0 && <Sql>{[...config.ddl, ...config.settings].join(';\n')}</Sql>}
            {selected ? <PlanTree plan={selected.plan} /> : <p className="empty">Not run yet.</p>}
          </Card>

          <Card title="First rows" flush>
            <RawRows label="First rows" {...done[0]!.run!.preview} />
          </Card>
        </>
      )}

      {style.experiment && (
        <p className="caption">
          <Link to="/experiments" search={{ id: style.experiment }}>Recorded results of {style.experiment}</Link>
        </p>
      )}
    </>
  )
}

const pending = (r: Row) => (r.running ? <span className="running">Running</span> : '–')
const COLUMNS: Column<Row>[] = [
  { id: 'name', header: 'Configuration', value: (r) => r.name },
  { id: 'plan', header: 'Plan', value: (r) => r.run?.facts.plan ?? null, cell: (r) => r.run ? <span className="wrap">{r.run.facts.plan}</span> : pending(r) },
  { id: 'pages', header: 'Pages', value: (r) => r.run?.pages ?? null, cell: (r) => (r.run ? int(r.run.pages) : '–'), numeric: true },
  { id: 'time', header: 'Live time', value: (r) => r.run?.exec_ms ?? null, cell: (r) => (r.run ? ms(r.run.exec_ms) : '–'), numeric: true },
  { id: 'recorded', header: 'Recorded time', value: (r) => r.recorded ?? null, cell: (r) => (r.recorded === undefined ? '–' : ms(r.recorded)), numeric: true },
  { id: 'size', header: 'Index size', value: (r) => r.run?.indexes[0]?.size_bytes ?? null,
    cell: (r) => (r.run?.indexes[0] ? bytes(r.run.indexes[0].size_bytes) : '–'), numeric: true },
]

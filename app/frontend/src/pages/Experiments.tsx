import { useQuery } from '@tanstack/react-query'
import { Link, useNavigate, useSearch } from '@tanstack/react-router'
import { useState } from 'react'
import { type Environment, type Experiment, experimentsQuery, type IndexBuild, type Recorded, recordedPlanQuery } from '../api'
import { Bars, BarLegend, toneOf } from '../Bars'
import { EXPERIMENTS } from '../content'
import { bytes, date, formatSql, int, ms } from '../format'
import { PlanTree } from '../PlanTree'
import { Badge, Card, type Column, DataTable, Failed, Fold, Loading, Page, Segmented, Sql } from '../ui'

const LAB: Record<string, string> = { X1: 'lookup', X2: 'hash', X3: 'time', X5: 'window' }

export function Experiments() {
  const search = useSearch({ from: '/experiments' })
  const navigate = useNavigate({ from: '/experiments' })
  const { data, error } = useQuery(experimentsQuery)
  const experiment = data?.experiments.find((e) => e.id === search.id) ?? data?.experiments[0]
  return (
    <Page title="Experiments" intro="Recorded results. Each bar is the median of seven runs.">
      {error ? <Failed error={error} /> : !data || !experiment ? <Loading height={480} /> : (
        <>
          <Segmented label="Experiment" value={experiment.id} onChange={(id) => navigate({ search: { id }, resetScroll: false })}
            options={data.experiments.map((e) => ({ value: e.id, label: `${e.id} ${EXPERIMENTS[e.id]?.short ?? ''}` }))} />
          <Detail key={experiment.id} e={experiment} />
          <Method env={data.environment} />
        </>
      )}
    </Page>
  )
}

function Detail({ e }: { e: Experiment }) {
  const [metric, setMetric] = useState<'time' | 'pages'>('time')
  const [run, setRun] = useState(() => e.results[0]!)
  const text = EXPERIMENTS[e.id]
  const tones = e.configs.map(toneOf)

  return (
    <>
      <Card title={text?.question ?? e.title} actions={LAB[e.id]
        ? <Link className="button" to="/queries" search={{ style: LAB[e.id] }}>Run it live</Link>
        : undefined}>
        {text && (
          <p>{text.finding} {text.why}</p>
        )}
        <p className="tags">
          {text && <Badge tone="info">{text.topic}</Badge>}
          {e.facts['shuffled ts correlation'] !== undefined && <Badge>correlation of ts with physical order: {e.facts['shuffled ts correlation']}</Badge>}
          {e.facts['telemetry ts correlation'] !== undefined && <Badge>correlation of ts with physical order: {e.facts['telemetry ts correlation']}</Badge>}
        </p>
      </Card>

      <Card title={metric === 'time' ? 'Execution time' : 'Pages read'}
        note="Each query has its own scale."
        actions={<Segmented label="Measure" value={metric} onChange={setMetric}
          options={[{ value: 'time', label: 'Time' }, { value: 'pages', label: 'Pages' }]} />}>
        <BarLegend tones={tones} />
        <div className="multiples">
          {e.queries.map((q) => (
            <div key={q.name}>
              <h3>{q.name}</h3>
              <Bars format={metric === 'time' ? ms : int} bars={e.configs.flatMap((c) => {
                const r = e.results.find((x) => x.config === c.name && x.query === q.name)
                return r ? [{
                  label: c.name, tone: toneOf(c), value: metric === 'time' ? r.exec_median_ms : r.pages,
                  tip: <><strong>{ms(r.exec_median_ms)}</strong> ({ms(r.exec_min_ms)} to {ms(r.exec_max_ms)}), {int(r.pages)} pages</>,
                }] : []
              })} />
            </div>
          ))}
        </div>
      </Card>

      {e.indexes.length > 0 && (
        <Card title="Index size and build time" flush>
          <DataTable label="Indexes" rows={e.indexes} columns={INDEXES} />
        </Card>
      )}

      <Fold title="All results and saved plans">
        <DataTable label="Every run" rows={e.results} columns={e.id === 'X3' || e.id === 'X4' ? [...RESULTS, ...RECHECK] : RESULTS}
          onRowClick={setRun} selected={(r) => r === run} />
        <SavedPlan e={e} run={run} />
      </Fold>
    </>
  )
}

function SavedPlan({ e, run }: { e: Experiment; run: Recorded }) {
  const { data, error } = useQuery(recordedPlanQuery(e.id, run.config, run.query))
  const config = e.configs.find((c) => c.name === run.config)
  return (
    <>
      <h3>{run.query}, {run.config}</h3>
      {error ? <Failed error={error} /> : !data ? <Loading /> : (
        <>
          <Sql>{[...(config?.ddl ?? []), ...(config?.settings ?? []), data.sql].map(formatSql).join(';\n\n')}</Sql>
          <PlanTree plan={data.plan} />
        </>
      )}
    </>
  )
}

function Method({ env }: { env: Environment }) {
  const pages = (key: string) => bytes(Number(env.settings[key]!.split(' ')[0]) * 8192)
  return (
    <Fold title="How it was measured">
      <p>One warm-up run, then seven timed runs by PostgreSQL’s own clock. “Forced” marks a plan set by hand.</p>
      <p>
        {date(env.timestamp_utc)}. {env.cpu}, {env.cpu_cores} cores, {env.ram_gb} GB. {env.postgres.split(' (')[0]} in
        Docker, {pages('shared_buffers')} of shared buffers, JIT off.
      </p>
    </Fold>
  )
}

const INDEXES: Column<IndexBuild>[] = [
  { id: 'config', header: 'Configuration', value: (r) => r.config },
  { id: 'method', header: 'Type', value: (r) => r.method },
  { id: 'size', header: 'Size', value: (r) => r.size_bytes, cell: (r) => bytes(r.size_bytes), numeric: true },
  { id: 'build', header: 'Build time', value: (r) => r.build_ms, cell: (r) => ms(r.build_ms), numeric: true },
]
const RESULTS: Column<Recorded>[] = [
  { id: 'query', header: 'Query', value: (r) => r.query },
  { id: 'config', header: 'Configuration', value: (r) => r.config },
  { id: 'plan', header: 'Plan', value: (r) => r.plan, cell: (r) => <span className="wrap">{r.plan}</span> },
  { id: 'pages', header: 'Pages', value: (r) => r.pages, cell: (r) => int(r.pages), numeric: true },
  { id: 'time', header: 'Median', value: (r) => r.exec_median_ms, cell: (r) => ms(r.exec_median_ms), numeric: true },
]
const RECHECK: Column<Recorded>[] = [
  { id: 'recheck', header: 'Rows discarded', value: (r) => r.rows_removed_by_recheck, cell: (r) => int(r.rows_removed_by_recheck), numeric: true },
]

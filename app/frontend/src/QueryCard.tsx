import { Code2 } from 'lucide-react'
import { type ReactNode, useState } from 'react'
import { type Params, type QueryName, type Rows, useNamed } from './api'
import { ms } from './format'
import { PlanTree } from './PlanTree'
import { Button, Card, Failed, Loading, RawRows, Sql } from './ui'

/** A card showing one query's result, with the SQL, plan and rows behind it one click away. */
export function QueryCard<N extends QueryName>({ title, note, name, params, height, flush, children }: {
  title: string; note?: ReactNode; name: N; params: Params; height?: number; flush?: boolean
  children: (rows: Rows[N][]) => ReactNode
}) {
  const [open, setOpen] = useState(false)
  const q = useNamed(name, params)
  return (
    <Card title={title} note={note} flush={flush} actions={
      <Button onClick={() => setOpen(!open)} pressed={open}>
        <Code2 size={16} aria-hidden />{open ? 'Hide query' : 'Show query'}
      </Button>
    }>
      {q.error ? <Failed error={q.error} /> : !q.data ? <Loading height={height} /> : children(q.data.rows)}
      {open && <Source name={name} params={params} />}
    </Card>
  )
}

function Source({ name, params }: { name: QueryName; params: Params }) {
  const { data, error } = useNamed(name, params, { explain: true })
  if (error) return <Failed error={error} />
  if (!data?.plan) return <Loading />
  const first = data.rows[0]
  return (
    <div className="source">
      <Sql>{data.sql}</Sql>
      <p className="caption">{data.rows.length} rows in {ms(data.ms)}</p>
      <PlanTree plan={data.plan} />
      {first && (
        <RawRows label="Result rows" columns={Object.keys(first)} rows={data.rows.map((r) => Object.values(r))} />
      )}
    </div>
  )
}

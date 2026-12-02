import { useMutation, useQuery } from '@tanstack/react-query'
import { Play } from 'lucide-react'
import { post, type SceneEvent, type SceneRun, scenesQuery } from '../api'
import { SCENES } from '../content'
import { Badge, Button, Card, Failed, Loading, Page } from '../ui'

export function Concurrency() {
  const { data, error } = useQuery(scenesQuery)
  return (
    <Page title="Concurrency"
      intro="Two ordinary database users, alice and bob, on separate connections.">
      {error ? <Failed error={error} /> : !data ? <Loading height={480} /> : data.map((s) => <Scene key={s.id} {...s} />)}
      <p className="caption">
        The penalty points are invented. They reset after each scene.
      </p>
    </Page>
  )
}

function Scene({ id, title }: { id: number; title: string }) {
  const run = useMutation({ mutationFn: () => post<SceneRun>(`concurrency/${id}`) })
  return (
    <Card title={title} note={SCENES[id]} actions={
      <Button primary={!run.data} onClick={() => run.mutate()} disabled={run.isPending}>
        <Play size={14} aria-hidden />{run.isPending ? 'Running' : run.data ? 'Run again' : 'Run'}
      </Button>
    }>
      {run.error && <Failed error={run.error} />}
      {run.data && <Transcript run={run.data} />}
    </Card>
  )
}

function Transcript({ run }: { run: SceneRun }) {
  return (
    <div className="transcript">
      <div className="step-row head">
        <span />
        {run.users.map((u) => <span key={u.pid}>{u.name} <small>process {u.pid}</small></span>)}
      </div>
      {run.events.map((e, i) => <Event key={i} e={e} />)}
    </div>
  )
}

function Event({ e }: { e: SceneEvent }) {
  switch (e.kind) {
    case 'step': {
      const text = e.text.trim()
      const kind = text.startsWith('>') ? 'sent' : text.startsWith('ERROR') ? 'error' : 'answer'
      return (
        <div className="step-row">
          <time>{(e.t * 1000).toFixed(0)} ms</time>
          {e.column === 1 && <span />}
          <code className={kind}>{text.replace(/^[>=] /, '')}</code>
        </div>
      )
    }
    case 'sessions':
      return (
        <div className="sessions">
          <p>pg_stat_activity: {e.text}</p>
          {e.sessions.map((s) => (
            <div key={s.pid}>
              <span>{s.user}</span>
              <Badge tone={s.blocked_by ? 'warning' : s.state === 'active' ? 'success' : 'neutral'}>
                {s.blocked_by ? `waiting for process ${s.blocked_by}` : s.state}
              </Badge>
            </div>
          ))}
        </div>
      )
    case 'check':
      return <p className="check"><Badge tone={e.ok ? 'success' : 'critical'}>{e.ok ? 'As expected' : 'Unexpected'}</Badge>{e.text}</p>
    case 'note':
      return <p className="note">{e.text}</p>
  }
}

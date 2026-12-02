import type { Plan, PlanNode } from './api'
import { int, ms } from './format'
import { Badge, type Tone } from './ui'

const TONES: Record<string, Tone> = {
  'Seq Scan': 'warning', 'Sort': 'warning', 'Index Scan': 'info', 'Index Only Scan': 'info',
  'Bitmap Index Scan': 'info', 'Bitmap Heap Scan': 'info',
}
const DETAILS = ['Index Cond', 'Recheck Cond', 'Filter', 'Hash Cond', 'Merge Cond', 'Join Filter'] as const

type Step = { node: PlanNode; depth: number; rows: number; time: number }

/** Depth-first list of steps. Counters in the plan are per loop, so they are scaled to totals. */
function steps(node: PlanNode, depth = 0, processes = 1): Step[] {
  const loops = node['Actual Loops']
  const below = node['Workers Launched'] !== undefined ? Number(node['Workers Launched']) + 1 : processes
  return [
    { node, depth, rows: node['Actual Rows'] * loops,
      // parallel processes run side by side: their loops don't add up to elapsed time
      time: (node['Actual Total Time'] ?? 0) * Math.max(1, loops / processes) },
    ...(node.Plans ?? []).flatMap((p) => steps(p, depth + 1, below)),
  ]
}

function notes(n: PlanNode) {
  const out: string[] = DETAILS.flatMap((k) => (n[k] ? [`${k}: ${n[k]}`] : []))
  if (Array.isArray(n['Sort Key'])) out.push(`Sort Key: ${n['Sort Key'].join(', ')}`)
  const loops = n['Actual Loops']
  const discarded = (k: string) => Number(n[k] ?? 0) * loops
  if (discarded('Rows Removed by Filter')) out.push(`Read and discarded ${int(discarded('Rows Removed by Filter'))} rows`)
  if (discarded('Rows Removed by Index Recheck')) out.push(`Rechecked and discarded ${int(discarded('Rows Removed by Index Recheck'))} rows`)
  if (n['Workers Launched']) out.push(`${n['Workers Launched']} parallel workers`)
  return out
}

export function PlanTree({ plan }: { plan: Plan }) {
  return (
    <div className="plan">
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Plan step</th><th className="num">Rows</th><th className="num">Pages</th><th className="num">Time</th></tr>
          </thead>
          <tbody>
            {steps(plan.Plan).map(({ node, depth, rows, time }, i) => (
              <tr key={i}>
                <td>
                  <div className="step" style={{ paddingLeft: depth * 18 }}>
                    <div>
                      {depth > 0 && <span className="elbow" aria-hidden>└</span>}
                      <Badge tone={TONES[node['Node Type']]}>{node['Node Type']}</Badge>
                      <span className="on">{String(node['Index Name'] ?? node['Relation Name'] ?? '')}</span>
                    </div>
                    {notes(node).map((t) => <code key={t}>{t}</code>)}
                  </div>
                </td>
                <td className="num">{int(rows)}</td>
                <td className="num">{int((node['Shared Hit Blocks'] ?? 0) + (node['Shared Read Blocks'] ?? 0))}</td>
                <td className="num">{ms(time)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="caption">
        Read from the bottom up. Pages and time include the steps underneath.
      </p>
    </div>
  )
}

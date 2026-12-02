import type { ReactNode } from 'react'

export type Bar = { label: string; value: number; tone: 'base' | 'index' | 'forced'; tip?: ReactNode }

/** Horizontal bars from zero, each labelled with its value. Every group has its own scale. */
export function Bars({ bars, format }: { bars: Bar[]; format: (n: number) => string }) {
  const max = Math.max(...bars.map((b) => b.value), 1e-9)
  return (
    <ul className="bars">
      {bars.map((b) => (
        <li key={b.label} tabIndex={b.tip ? 0 : undefined}>
          <span className="bar-label">{b.label}</span>
          <span className="bar-track">
            <span className={`bar ${b.tone}`} style={{ width: `calc((100% - 84px) * ${b.value / max})`, minWidth: b.value ? undefined : 0 }} />
            <span className="bar-value">{format(b.value)}</span>
          </span>
          {b.tip && <span className="tooltip">{b.tip}</span>}
        </li>
      ))}
    </ul>
  )
}

export const toneOf = (c: { name: string; ddl: string[] }): Bar['tone'] =>
  c.name.includes('forced') ? 'forced' : c.ddl.length ? 'index' : 'base'

export const BarLegend = ({ tones }: { tones: Bar['tone'][] }) => {
  const names = { base: 'No added index', index: 'With the index', forced: 'Plan forced by a planner setting' }
  const shown = (['base', 'index', 'forced'] as const).filter((t) => tones.includes(t))
  return shown.length < 2 ? null : (
    <ul className="legend">{shown.map((t) => <li key={t}><i className={`swatch bar ${t}`} />{names[t]}</li>)}</ul>
  )
}

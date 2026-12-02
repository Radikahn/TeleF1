import { type KeyboardEvent, type PointerEvent, useEffect, useId, useMemo, useRef, useState } from 'react'

export type Point = { x: number; y: number; mark?: string }
export type Series = { name: string; color: string; points: Point[] }

const M = { top: 12, right: 16, bottom: 36, left: 56 }

function ticks(min: number, max: number, count: number) {
  const raw = (max - min) / count
  const mag = 10 ** Math.floor(Math.log10(raw))
  // 25 is a round step, 2.5 is not: laps are whole numbers
  const step = (mag >= 10 ? [1, 2, 2.5, 5, 10] : [1, 2, 5, 10]).map((s) => s * mag).find((s) => s >= raw) ?? raw
  const out: number[] = []
  for (let v = Math.ceil(min / step) * step; v <= max + step / 1e6; v += step) out.push(v)
  return out
}

export function LineChart({ series, height = 280, xLabel, yDomain, formatX, formatY, formatTick, marker, onPick, label }: {
  series: Series[]; height?: number; xLabel: string; label: string
  yDomain: [number, number]                  // anything above the top runs off the chart
  formatX: (x: number) => string; formatY: (y: number) => string; formatTick?: (y: number) => string
  marker?: number; onPick?: (x: number) => void
}) {
  const box = useRef<HTMLDivElement>(null)
  const clip = useId()
  const [width, setWidth] = useState(0)
  const [hover, setHover] = useState<number | null>(null)

  useEffect(() => {
    const el = box.current!
    const observer = new ResizeObserver(() => setWidth(el.clientWidth))
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const xs = useMemo(
    () => [...new Set(series.flatMap((s) => s.points.map((p) => p.x)))].sort((a, b) => a - b), [series])
  const [x0, x1] = [xs[0] ?? 0, xs.at(-1) ?? 1]
  const [y0, y1] = yDomain
  const inner = { w: Math.max(0, width - M.left - M.right), h: height - M.top - M.bottom }
  const px = (x: number) => M.left + ((x - x0) / (x1 - x0 || 1)) * inner.w
  const py = (y: number) => M.top + (1 - (y - y0) / (y1 - y0)) * inner.h
  const nearest = (points: Point[], x: number) =>
    points.reduce<Point | undefined>((best, p) => (!best || Math.abs(p.x - x) < Math.abs(best.x - x) ? p : best), undefined)
  const step = xs.length > 1 ? (x1 - x0) / (xs.length - 1) : 1

  const move = (e: PointerEvent) => {
    const at = x0 + ((e.clientX - box.current!.getBoundingClientRect().left - M.left) / inner.w) * (x1 - x0)
    setHover(xs.reduce((best, x) => (Math.abs(x - at) < Math.abs(best - at) ? x : best), x0))
  }
  const key = (e: KeyboardEvent) => {
    const i = xs.indexOf(hover ?? marker ?? x0)
    const to = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: xs.length - 1 }[e.key]
    if (to !== undefined) {
      e.preventDefault()
      setHover(xs[Math.min(xs.length - 1, Math.max(0, to))]!)
    } else if (e.key === 'Enter' && hover !== null) onPick?.(hover)
  }

  const read = hover === null ? [] : series.flatMap((s) => {
    const p = nearest(s.points, hover)
    return p && Math.abs(p.x - hover) <= step * 1.5 ? [{ ...p, name: s.name, color: s.color }] : []
  })

  return (
    <div>
      <ul className="legend">
        {series.map((s) => <li key={s.name}><i className="key" style={{ background: s.color }} />{s.name}</li>)}
      </ul>
      <div className="chart" ref={box} style={{ height }}>
        {width > 0 && (
          <svg width={width} height={height} tabIndex={0} role="img" aria-label={label}
            style={{ cursor: onPick ? 'pointer' : undefined }}
            onPointerMove={move} onPointerLeave={() => setHover(null)} onKeyDown={key} onBlur={() => setHover(null)}
            onClick={() => hover !== null && onPick?.(hover)}>
            <clipPath id={clip}><rect x={M.left - 5} y={M.top} width={inner.w + 10} height={inner.h} /></clipPath>
            {ticks(y0, y1, 5).map((t) => (
              <g key={t}>
                <line className="grid" x1={M.left} x2={M.left + inner.w} y1={py(t)} y2={py(t)} />
                <text className="tick" x={M.left - 8} y={py(t)} dy="0.32em" textAnchor="end">{(formatTick ?? formatY)(t)}</text>
              </g>
            ))}
            {ticks(x0, x1, Math.max(3, Math.min(10, inner.w / 80))).map((t) => (
              <text key={t} className="tick" x={px(t)} y={height - M.bottom + 16} textAnchor="middle">{formatX(t)}</text>
            ))}
            <text className="tick" x={M.left + inner.w} y={height - 4} textAnchor="end">{xLabel}</text>
            {marker !== undefined && <line className="marker" x1={px(marker)} x2={px(marker)} y1={M.top} y2={M.top + inner.h} />}
            <g clipPath={`url(#${CSS.escape(clip)})`}>
              {series.map((s) => (
                <g key={s.name}>
                  <path className="line" stroke={s.color}
                    d={s.points.map((p, i) => `${i ? 'L' : 'M'}${px(p.x).toFixed(1)},${py(p.y).toFixed(1)}`).join('')} />
                  {s.points.filter((p) => p.mark).map((p) => (
                    <circle key={p.x} className="dot" cx={px(p.x)} cy={Math.max(M.top + 6, py(p.y))} r={4.5} fill={s.color} />
                  ))}
                </g>
              ))}
              {hover !== null && <line className="cross" x1={px(hover)} x2={px(hover)} y1={M.top} y2={M.top + inner.h} />}
              {read.map((p) => <circle key={p.name} className="dot" cx={px(p.x)} cy={Math.max(M.top + 6, py(p.y))} r={4.5} fill={p.color} />)}
            </g>
          </svg>
        )}
        {hover !== null && read.length > 0 && (
          <div className="tooltip" style={px(hover) > width / 2 ? { right: width - px(hover) + 12 } : { left: px(hover) + 12 }}>
            <p>{xLabel} {formatX(hover)}</p>
            {read.map((p) => (
              <div key={p.name}>
                <i className="key" style={{ background: p.color }} />
                <strong>{formatY(p.y)}</strong><span>{p.name}{p.mark && `, ${p.mark}`}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

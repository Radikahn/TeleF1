import { useNavigate, useSearch } from '@tanstack/react-router'
import { useMemo } from 'react'
import { type Gap, type Lap, type Result, type Sample, type Stint, useNamed } from '../api'
import { date, gap, int, lapTime } from '../format'
import { LineChart, type Series } from '../LineChart'
import { QueryCard } from '../QueryCard'
import type { RaceSearch } from '../router'
import { Badge, Card, type Column, DataTable, Failed, Loading, Page, Select, Stats } from '../ui'

const COLORS = ['var(--series-1)', 'var(--series-2)'] as const
const DEFAULT_YEAR = 2023
const DEFAULT_RACE = 'Monaco Grand Prix'

type Pair = { id: number; name: string; color: string }[]

export function Races() {
  const search = useSearch({ from: '/races' })
  const navigate = useNavigate({ from: '/races' })
  const set = (next: RaceSearch) => navigate({ search: (s) => ({ ...s, ...next }), replace: true, resetScroll: false })

  const seasons = useNamed('seasons', {})
  const year = search.year ?? DEFAULT_YEAR
  const races = useNamed('races', { year })
  const list = races.data?.rows ?? []
  const race = list.find((r) => r.raceid === search.raceid) ?? list.find((r) => r.race === DEFAULT_RACE) ?? list[0]

  const results = useNamed('results', { raceid: race?.raceid })
  const drivers = useMemo(() => results.data?.rows.filter((r) => r.laps > 0) ?? [], [results.data])
  const pick = (id: number | undefined, not?: number) =>
    drivers.find((d) => d.driverid === id && id !== not) ?? drivers.find((d) => d.driverid !== not)
  const a = pick(search.a)
  const b = pick(search.b, a?.driverid)
  const lastLap = Math.max(1, a?.laps ?? 1, b?.laps ?? 1)
  const lap = Math.min(search.lap ?? 20, lastLap)
  const pair = useMemo<Pair>(
    () => [a, b].flatMap((d, i) => (d ? [{ id: d.driverid, name: d.driver, color: COLORS[i]! }] : [])), [a, b])

  const hasTelemetry = seasons.data?.rows.find((s) => s.year === year)?.has_telemetry
  const error = seasons.error ?? races.error ?? results.error
  const ids = { raceid: race?.raceid, a: a?.driverid, b: b?.driverid }
  const options = (other?: Result) =>
    drivers.map((d) => ({ value: d.driverid, label: d.driver, disabled: d.driverid === other?.driverid }))

  return (
    <Page title="Races" intro="Pick a race and compare two drivers.">
      <div className="filters">
        <Select label="Season" value={year} onChange={(v) => set({ year: v, raceid: undefined, a: undefined, b: undefined, lap: undefined })}
          options={seasons.data?.rows.map((s) => ({ value: s.year, label: String(s.year) })) ?? []} />
        <Select label="Race" value={race?.raceid} onChange={(v) => set({ raceid: v, lap: undefined })}
          options={list.map((r) => ({ value: r.raceid, label: r.race }))} />
        <Select label="Driver 1" swatch={COLORS[0]} value={a?.driverid} options={options(b)}
          onChange={(v) => set({ a: v, b: b?.driverid })} />
        <Select label="Driver 2" swatch={COLORS[1]} value={b?.driverid} options={options(a)}
          onChange={(v) => set({ a: a?.driverid, b: v })} />
      </div>

      {error ? <Failed error={error} /> : !race || !a || !b ? <Loading height={480} /> : (
        <>
          <QueryCard title={`${race.year} ${race.race}`} note={`${race.circuit}, ${date(race.date)}`} name="races" params={{ year }}>{() => <Stats items={[
            { label: 'Winner', value: race.winner ?? 'None', detail: race.winning_constructor },
            { label: 'Fastest lap', value: race.fastest_lap_ms ? lapTime(race.fastest_lap_ms) : 'None',
              detail: race.fastest_lap_driver && `${race.fastest_lap_driver}, lap ${race.fastest_lap}` },
            { label: 'Classified', value: `${race.classified} of ${race.starters}` },
            { label: 'Pit stops', value: race.pit_stops ?? 'No data', detail: race.pit_stops === null && 'Recorded from 2011' },
          ]} />}</QueryCard>

          <QueryCard title="Lap times" name="laps" params={ids} height={330}
            note="Select a lap to see it below. Dots are pit stops.">
            {(rows) => <LapChart rows={rows} pair={pair} lap={lap} onPick={(v) => set({ lap: v })} />}
          </QueryCard>

          <div className="lap-picker">
            <label htmlFor="lap">Lap {lap} of {lastLap}</label>
            <input id="lap" type="range" min={1} max={lastLap} value={lap} onChange={(e) => set({ lap: Number(e.target.value) })} />
          </div>

          <div className="columns wide-left">
            {hasTelemetry ? (
              <QueryCard title={`Speed on lap ${lap}`} name="speed" params={{ ...ids, lap }} height={330}
                note={<><Badge tone="info">Generated</Badge> from the real lap time</>}>
                {(rows) => <SpeedChart rows={rows} pair={pair} lap={lap} />}
              </QueryCard>
            ) : (
              <Card title={`Speed on lap ${lap}`}>
                <p className="empty">Telemetry covers 2023 only.</p>
              </Card>
            )}
            <QueryCard title={`Order after lap ${lap}`} name="gaps" params={{ raceid: race.raceid, lap }} height={330} flush
              note="From fn_gap_to_leader">
              {(rows) => <Order rows={rows} pair={pair} />}
            </QueryCard>
          </div>

          <QueryCard title="Stint pace" name="stints" params={ids} flush
            note="From fn_stint_pace, without lap 1 and pit laps">
            {(rows) => <DataTable label="Stint pace" rows={rows} columns={STINTS} />}
          </QueryCard>

          <QueryCard title="Race result" name="results" params={{ raceid: race.raceid }} flush>
            {(rows) => <DataTable label="Race result" rows={rows} columns={RESULTS} />}
          </QueryCard>
        </>
      )}
    </Page>
  )
}

function LapChart({ rows, pair, lap, onPick }: { rows: Lap[]; pair: Pair; lap: number; onPick: (lap: number) => void }) {
  const { series, domain, off } = useMemo(() => {
    const times = rows.map((r) => r.ms).sort((x, y) => x - y)
    const median = times[Math.floor(times.length / 2)] ?? 90_000
    const fastest = times[0] ?? 80_000
    // a red-flag lap can last an hour; let it run off the top instead of flattening every other lap
    const top = Math.min((times.at(-1) ?? 100_000) + 1000, median * 1.35)
    return {
      series: pair.map<Series>((d) => ({
        name: d.name, color: d.color,
        points: rows.filter((r) => r.driverid === d.id).map((r) => ({ x: r.lap, y: r.ms, mark: r.pitted ? 'pitted' : undefined })),
      })),
      domain: [Math.floor(fastest / 1000) * 1000 - 1000, top] as [number, number],
      off: times.filter((t) => t > top).length,
    }
  }, [rows, pair])
  if (!rows.length) return <p className="empty">Ergast has no lap times for these two drivers in this race.</p>
  return (
    <>
      <LineChart label={`Lap times of ${pair.map((d) => d.name).join(' and ')}`} series={series} xLabel="Lap"
        yDomain={domain} formatX={int} formatY={(v) => lapTime(v)} formatTick={(v) => lapTime(v, 0)} marker={lap} onPick={onPick} />
      {off > 0 && <p className="caption">{off === 1 ? '1 slow lap is' : `${off} slow laps are`} off the chart.</p>}
    </>
  )
}

function SpeedChart({ rows, pair, lap }: { rows: Sample[]; pair: Pair; lap: number }) {
  const series = useMemo(() => pair.flatMap<Series>((d) => {
    const points = rows.filter((r) => r.driverid === d.id).map((r) => ({ x: r.seconds, y: r.speed }))
    return points.length ? [{ name: d.name, color: d.color, points }] : []
  }), [rows, pair])
  if (!series.length) return <p className="empty">Neither driver completed lap {lap}.</p>
  return (
    <LineChart label={`Speed on lap ${lap}`} series={series} xLabel="Seconds" yDomain={[0, 350]}
      formatX={(v) => String(+v.toFixed(1))} formatY={(v) => `${int(v)} km/h`} formatTick={int} />
  )
}

function Order({ rows, pair }: { rows: Gap[]; pair: Pair }) {
  const columns = useMemo<Column<Gap>[]>(() => [
    { id: 'pos', header: 'Pos', value: (r) => r.pos, numeric: true },
    { id: 'driver', header: 'Driver', value: (r) => r.driver, cell: (r) => {
      const color = pair.find((d) => d.id === r.driverid)?.color
      return <span className="with-key">{r.driver}{color && <i className="key" style={{ background: color }} />}</span>
    } },
    { id: 'gap', header: 'To leader', value: (r) => r.gap_ms, numeric: true, cell: (r) => (r.gap_ms ? gap(r.gap_ms) : 'Leader') },
    { id: 'interval', header: 'To car ahead', value: (r) => r.interval_ms, numeric: true,
      cell: (r) => (r.interval_ms === null ? '–' : gap(r.interval_ms)) },
  ], [pair])
  return <DataTable label="Running order" rows={rows} columns={columns} maxHeight={330}
    selected={(r) => pair.some((d) => d.id === r.driverid)} />
}

const time = (v: number | null) => (v === null ? '–' : lapTime(v))
const STINTS: Column<Stint>[] = [
  { id: 'driver', header: 'Driver', value: (r) => r.driver },
  { id: 'stint', header: 'Stint', value: (r) => r.stint, numeric: true },
  { id: 'laps', header: 'Laps', value: (r) => r.first_lap, cell: (r) => `${r.first_lap} to ${r.last_lap}`, numeric: true },
  { id: 'used', header: 'Laps counted', value: (r) => r.laps_used, numeric: true },
  { id: 'median', header: 'Median', value: (r) => r.median_ms, cell: (r) => time(r.median_ms), numeric: true },
  { id: 'avg', header: 'Average', value: (r) => r.avg_ms, cell: (r) => time(r.avg_ms), numeric: true },
  { id: 'best', header: 'Best', value: (r) => r.best_ms, cell: (r) => time(r.best_ms), numeric: true },
]

const RESULTS: Column<Result>[] = [
  { id: 'place', header: 'Pos', value: (r) => r.place, cell: (r) => r.position ?? '–', numeric: true },
  { id: 'driver', header: 'Driver', value: (r) => r.driver },
  { id: 'constructor', header: 'Constructor', value: (r) => r.constructor },
  { id: 'grid', header: 'Grid', value: (r) => r.grid, cell: (r) => r.grid || (r.laps ? 'Pit lane' : '–'), numeric: true },
  { id: 'laps', header: 'Laps', value: (r) => r.laps, numeric: true },
  { id: 'points', header: 'Points', value: (r) => r.points, numeric: true },
  { id: 'status', header: 'Status', value: (r) => r.status,
    cell: (r) => <Badge tone={r.status === 'Finished' ? 'success' : r.position ? 'neutral' : 'warning'}>{r.status}</Badge> },
]

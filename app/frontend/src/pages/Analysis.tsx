import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { type Analysis, analysisQuery, type QualityCheck, type TeamInterval, type TimeComparison } from '../api'
import { Bars } from '../Bars'
import { LIMITS } from '../content'
import { int, ms } from '../format'
import { Badge, Card, type Column, DataTable, Failed, Loading, Page, Segmented, Stats } from '../ui'

const pValue = (p: number) => (p < 0.001 ? 'p < 0.001' : `p = ${p.toFixed(3)}`)
const signed = (n: number) => `${n < 0 ? '−' : '+'}${Math.abs(n).toFixed(2)} s`

export function AnalysisPage() {
  const { data, error } = useQuery(analysisQuery)
  return (
    <Page title="Analysis" intro="Three statistical tests, and the checks behind the data.">
      {error ? <Failed error={error} /> : !data ? <Loading height={480} /> : (
        <>
          <Grid grid={data.grid} />
          <Pits pits={data.pits} />
          <Card title="Are small differences between indexes real?" flush
            note="Mann–Whitney tests on seven runs each, Holm-corrected.">
            <DataTable label="Index comparisons" rows={data.times} columns={TIMES} />
          </Card>
          <Card title="Data checks" flush
            note={`${data.quality.filter((c) => !c.found).length} more checks found nothing. Repairs are in views, and the source tables are unchanged.`}>
            <DataTable label="Data checks" rows={data.quality.filter((c) => c.found)} columns={QUALITY} />
          </Card>
          <Card title="Limits and bias">
            <ul className="limits">{LIMITS.map((l) => <li key={l}>{l}</li>)}</ul>
          </Card>
        </>
      )}
    </Page>
  )
}

function Grid({ grid }: { grid: Analysis['grid'] }) {
  const [who, setWho] = useState<'finishers' | 'starters'>('finishers')
  const onlyFinishers = who === 'starters' && 'Finishers only'
  const bins = who === 'finishers' ? grid.bins : grid.bins_all_starters
  return (
    <Card title="Do drivers finish where they start?"
      note="Races by the correlation of starting and finishing place. 1 is the same order, 0 is no link."
      actions={<Segmented label="Drivers included" value={who} onChange={setWho}
        options={[{ value: 'finishers', label: 'Finishers' }, { value: 'starters', label: 'All starters' }]} />}>
      <Stats items={[
        { label: 'Median correlation', value: (who === 'finishers' ? grid.median_rho : grid.median_rho_all_starters).toFixed(2),
          detail: who === 'finishers' ? `95% interval ${grid.ci[0].toFixed(2)} to ${grid.ci[1].toFixed(2)}` : 'Retirements ranked last' },
        { label: 'Races', value: int(grid.races), detail: '2014 to 2023' },
        { label: 'Above zero', value: `${grid.positive} of ${grid.races}`, detail: onlyFinishers },
        { label: 'Wilcoxon test', value: pValue(grid.p), detail: onlyFinishers },
      ]} />
      <Bars format={(n) => int(n)} bars={bins.map((b) => ({
        label: `${b.from.toFixed(1)} to ${b.to.toFixed(1)}`.replaceAll('-', '−'), value: b.races, tone: 'index',
      }))} />
      <p>Mostly, yes. But fast cars also qualify well, so this is a link, not a cause.</p>
    </Card>
  )
}

function Pits({ pits }: { pits: Analysis['pits'] }) {
  return (
    <Card title="Do teams differ in pit-lane time?"
      note="Seconds against each race’s median team, 2023. Left is faster. Lines are 95% intervals.">
      <Stats items={[
        { label: 'Friedman test', value: pValue(pits.p), detail: `chi² ${pits.chi2.toFixed(1)}, df ${pits.df}` },
        { label: 'Kendall’s W', value: pits.kendall_w.toFixed(2), detail: '1 is the same order every race' },
        { label: 'Races', value: int(pits.races), detail: `${pits.races_left_out} left out, missing a team` },
        { label: 'Pit stops', value: int(pits.stops), detail: 'Without red-flag stops' },
      ]} />
      <Intervals teams={pits.by_team} />
      <p>Some do. Where the lines overlap, the order isn’t certain.</p>
    </Card>
  )
}

function Intervals({ teams }: { teams: TeamInterval[] }) {
  const end = Math.ceil(Math.max(...teams.flatMap((t) => [-t.lo, t.hi])) * 5) / 5
  const at = (n: number) => `${((n + end) / (2 * end)) * 100}%`
  return (
    <ul className="intervals">
      {teams.map((t) => (
        <li key={t.team} title={`${signed(t.lo)} to ${signed(t.hi)}`}>
          <span>{t.team}</span>
          <span className="track" aria-hidden>
            <i className="zero" style={{ left: '50%' }} />
            <i className="range" style={{ left: at(t.lo), right: `calc(100% - ${at(t.hi)})` }} />
            <i className="point" style={{ left: at(t.median) }} />
          </span>
          <strong>{signed(t.median)}<span className="sr">, interval {signed(t.lo)} to {signed(t.hi)}</span></strong>
        </li>
      ))}
      <li className="axis" aria-hidden><span><i>{signed(-end)}</i><i>0</i><i>{signed(end)}</i></span></li>
    </ul>
  )
}

const TIMES: Column<TimeComparison>[] = [
  { id: 'label', header: 'Comparison', value: (r) => r.label, cell: (r) => <>{r.experiment}: {r.label}</> },
  { id: 'a', header: 'First', value: (r) => r.a_ms, cell: (r) => <><span className="wrap">{r.a}</span>{ms(r.a_ms)}</> },
  { id: 'b', header: 'Second', value: (r) => r.b_ms, cell: (r) => <><span className="wrap">{r.b}</span>{ms(r.b_ms)}</> },
  { id: 'p', header: 'p', value: (r) => r.p_holm, cell: (r) => r.p_holm.toFixed(3), numeric: true },
  { id: 'differs', header: 'Result', value: (r) => (r.differs ? 0 : 1),
    cell: (r) => <Badge tone={r.differs ? 'success' : 'neutral'}>{r.differs ? 'Different' : 'Can’t tell apart'}</Badge> },
]
const QUALITY: Column<QualityCheck>[] = [
  { id: 'name', header: 'Check', value: (r) => r.name },
  { id: 'found', header: 'Rows', value: (r) => r.found, cell: (r) => int(r.found), numeric: true },
  { id: 'handling', header: 'What was done', value: (r) => r.handling, cell: (r) => <span className="wrap">{r.handling}</span> },
]

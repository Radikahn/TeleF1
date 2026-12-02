import { keepPreviousData, queryOptions, useQuery } from '@tanstack/react-query'

// ---- types ----------------------------------------------------------------

export type PlanNode = {
  'Node Type': string
  Plans?: PlanNode[]
  'Actual Rows': number
  'Actual Loops': number
  'Actual Total Time'?: number
  'Shared Hit Blocks'?: number
  'Shared Read Blocks'?: number
  [key: string]: unknown
}
export type Plan = { Plan: PlanNode; 'Execution Time': number; 'Planning Time': number }

export type Season = { year: number; races: number; has_telemetry: boolean }
export type Race = {
  raceid: number; year: number; round: number; race: string; date: string; circuit: string
  winner: string | null; winning_constructor: string | null
  starters: number; classified: number; pit_stops: number | null
  fastest_lap_driver: string | null; fastest_lap: number | null; fastest_lap_ms: number | null
}
export type Result = {
  place: number; position: number | null; driverid: number; driver: string; constructor: string
  grid: number; laps: number; points: number; status: string
}
export type Lap = { driverid: number; lap: number; ms: number; position: number; pitted: boolean }
export type Stint = {
  driverid: number; driver: string; stint: number; first_lap: number; last_lap: number
  laps_used: number; avg_ms: number | null; median_ms: number | null; best_ms: number | null
}
export type Gap = {
  pos: number; driverid: number; driver: string; gap_ms: number; interval_ms: number | null
}
export type Sample = {
  driverid: number; seconds: number; speed: number; gear: number; throttle: number; brake: boolean
}

/** Row type of each named query in app/queries.py. */
export type Rows = {
  seasons: Season; races: Race; results: Result; laps: Lap; stints: Stint; gaps: Gap; speed: Sample
}
export type QueryName = keyof Rows
export type Params = Partial<Record<'year' | 'raceid' | 'a' | 'b' | 'lap', number>>
export type QueryResult<T> = { rows: T[]; sql: string; ms: number; plan?: Plan }

export type Config = { name: string; ddl: string[]; settings: string[] }
export type NamedSql = { name: string; sql: string }
export type Recorded = {
  config: string; query: string; plan: string; pages: number
  exec_median_ms: number; exec_min_ms: number; exec_max_ms: number
  lossy_heap_blocks: number; rows_removed_by_recheck: number
}
export type IndexBuild = { config: string; index: string; method: string; build_ms: number; size_bytes: number }
export type Experiment = {
  id: string; title: string; table: string; configs: Config[]; queries: NamedSql[]
  results: Recorded[]; indexes: IndexBuild[]; facts: Record<string, number>
}
export type Environment = {
  timestamp_utc: string; cpu: string; cpu_cores: number; ram_gb: number; postgres: string
  settings: Record<string, string>
}

type Bin = { from: number; to: number; races: number }
export type QualityCheck = { name: string; found: number; expected: number; meaning: string; handling: string }
export type TeamInterval = { team: string; median: number; lo: number; hi: number }
export type TimeComparison = {
  label: string; experiment: string; a: string; b: string; a_ms: number; b_ms: number
  ratio: number; p_holm: number; differs: boolean
}
export type Analysis = {
  quality: QualityCheck[]
  grid: {
    races: number; median_rho: number; ci: [number, number]; p: number; positive: number
    median_rho_all_starters: number; bins: Bin[]; bins_all_starters: Bin[]
  }
  pits: {
    races: number; races_left_out: number; teams: number; stops: number
    chi2: number; df: number; p: number; kendall_w: number; by_team: TeamInterval[]
  }
  times: TimeComparison[]
}

export type LabStyle = {
  id: string; name: string; experiment: string | null; table: string
  configs: Config[]; queries: NamedSql[]
}
export type LabRun = {
  config: string; exec_ms: number; pages: number; plan: Plan; indexes: IndexBuild[]
  facts: { plan: string; has_sort: boolean }
  preview: { columns: string[]; rows: unknown[][] }
}

export type Table = {
  name: string; rows: number; heap_bytes: number; index_bytes: number
  columns: { name: string; type: string; not_null: boolean }[]
  constraints: { name: string; type: string; definition: string; target: string; columns: string[] }[]
  indexes: { name: string; method: string; bytes: number; definition: string }[]
}
export type Schema = { tables: Table[]; version: string; database_bytes: number }

export type SceneEvent = { t: number; text: string } & (
  | { kind: 'step'; column: 0 | 1 }
  | { kind: 'sessions'; sessions: { pid: number; user: string; state: string; blocked_by: number | null }[] }
  | { kind: 'check'; ok: boolean }
  | { kind: 'note' }
)
export type SceneRun = { ok: boolean; users: { name: string; pid: number }[]; events: SceneEvent[] }

// ---- requests -------------------------------------------------------------

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(`/api/${path}`, init)
  } catch {
    throw new Error("Can't reach the app server. Start it with `make app`.")
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : `The server answered ${res.status}.`)
  }
  return res.json()
}

export const post = <T,>(path: string, body: unknown = {}) =>
  request<T>(path, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
  })

const search = (params: Record<string, string | number | boolean>) =>
  new URLSearchParams(Object.entries(params).map(([k, v]) => [k, String(v)])).toString()

const get = <T,>(path: string) => queryOptions({ queryKey: [path], queryFn: () => request<T>(path) })

export const schemaQuery = get<Schema>('schema')
export const experimentsQuery = get<{ environment: Environment; experiments: Experiment[] }>('experiments')
export const analysisQuery = get<Analysis>('analysis')
export const labQuery = get<LabStyle[]>('lab')
export const scenesQuery = get<{ id: number; title: string }[]>('concurrency')
export const recordedPlanQuery = (experiment: string, config: string, query: string) =>
  get<{ sql: string; plan: Plan }>(`experiments/plan?${search({ experiment, config, query })}`)

/** A named query from app/queries.py. Waits until every parameter is known. */
export function useNamed<N extends QueryName>(
  name: N, params: Params, { explain = false, enabled = true } = {},
) {
  const ready = Object.values(params).every((v) => v !== undefined)
  return useQuery({
    ...get<QueryResult<Rows[N]>>(
      `query/${name}?${search({ ...(params as Record<string, number>), ...(explain && { explain }) })}`),
    enabled: enabled && ready,
    placeholderData: keepPreviousData,
  })
}

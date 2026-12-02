import { useQuery } from '@tanstack/react-query'
import { createRootRoute, createRoute, createRouter, Link, Outlet } from '@tanstack/react-router'
import { ChartNoAxesColumn, Flag, House, Sigma, SquareTerminal, Table2, Users } from 'lucide-react'
import { schemaQuery } from './api'
import { AnalysisPage } from './pages/Analysis'
import { Concurrency } from './pages/Concurrency'
import { Experiments } from './pages/Experiments'
import { Lab } from './pages/Lab'
import { Overview } from './pages/Overview'
import { Races } from './pages/Races'
import { SchemaPage } from './pages/Schema'
import { Page } from './ui'

const NAV = [
  { to: '/', label: 'Overview', icon: House },
  { to: '/races', label: 'Races', icon: Flag },
  { to: '/queries', label: 'Query lab', icon: SquareTerminal },
  { to: '/experiments', label: 'Experiments', icon: ChartNoAxesColumn },
  { to: '/analysis', label: 'Analysis', icon: Sigma },
  { to: '/concurrency', label: 'Concurrency', icon: Users },
  { to: '/schema', label: 'Schema', icon: Table2 },
] as const

function Shell() {
  const db = useQuery(schemaQuery)
  return (
    <>
      <a className="skip" href="#main">Skip to content</a>
      <header className="topbar">
        <img src="/favicon.svg" alt="" width={28} height={28} />
        <span>F1 race telemetry database</span>
        <span className="db" data-state={db.isError ? 'down' : db.data ? 'up' : 'wait'}>
          {db.isError ? 'Database offline' : db.data ? `PostgreSQL ${db.data.version}` : 'Connecting'}
        </span>
      </header>
      <nav className="nav" aria-label="Pages">
        {NAV.map(({ to, label, icon: Icon }) => (
          <Link key={to} to={to} activeOptions={{ exact: to === '/', includeSearch: false }}>
            <Icon size={18} aria-hidden />{label}
          </Link>
        ))}
      </nav>
      <main id="main"><Outlet /></main>
    </>
  )
}

const root = createRootRoute({
  component: Shell,
  notFoundComponent: () => <Page title="Page not found" intro={<>Go back to the <Link to="/">overview</Link>.</>}>{null}</Page>,
})

const int = (v: unknown) => (Number.isInteger(Number(v)) && Number(v) > 0 ? Number(v) : undefined)
const str = (v: unknown) => (typeof v === 'string' && v ? v : undefined)

// What each page shows lives in the URL, so any view can be linked to or reloaded.
export type RaceSearch = { year?: number; raceid?: number; a?: number; b?: number; lap?: number }

const routes = [
  createRoute({ getParentRoute: () => root, path: '/', component: Overview }),
  createRoute({
    getParentRoute: () => root, path: '/races', component: Races,
    validateSearch: (s: Record<string, unknown>): RaceSearch =>
      ({ year: int(s.year), raceid: int(s.raceid), a: int(s.a), b: int(s.b), lap: int(s.lap) }),
  }),
  createRoute({
    getParentRoute: () => root, path: '/queries', component: Lab,
    validateSearch: (s: Record<string, unknown>): { style?: string; query?: string } =>
      ({ style: str(s.style), query: str(s.query) }),
  }),
  createRoute({
    getParentRoute: () => root, path: '/experiments', component: Experiments,
    validateSearch: (s: Record<string, unknown>): { id?: string } => ({ id: str(s.id) }),
  }),
  createRoute({ getParentRoute: () => root, path: '/analysis', component: AnalysisPage }),
  createRoute({ getParentRoute: () => root, path: '/concurrency', component: Concurrency }),
  createRoute({
    getParentRoute: () => root, path: '/schema', component: SchemaPage,
    validateSearch: (s: Record<string, unknown>): { table?: string } => ({ table: str(s.table) }),
  }),
] as const

export const router = createRouter({ routeTree: root.addChildren(routes), scrollRestoration: true })

declare module '@tanstack/react-router' {
  interface Register { router: typeof router }
}

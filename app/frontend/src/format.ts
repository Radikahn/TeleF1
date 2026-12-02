const whole = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })

export const int = (n: number) => whole.format(n)
export const short = (n: number) => compact.format(n)

/** Query time: three significant digits, so 0.007 ms and 134 ms both read well. */
export const ms = (n: number) =>
  `${n >= 100 ? int(n) : n >= 10 ? n.toFixed(1) : n >= 1 ? n.toFixed(2) : n.toFixed(3)} ms`

export function bytes(n: number) {
  if (n < 1024) return `${n} B`
  const units = ['kB', 'MB', 'GB']
  let i = -1
  do { n /= 1024; i++ } while (n >= 1024 && i < units.length - 1)
  return `${n >= 100 ? n.toFixed(0) : n.toFixed(1).replace(/\.0$/, '')} ${units[i]}`
}

/** 77212 -> 1:17.212 */
export function lapTime(msTotal: number, decimals = 3) {
  const rounded = Math.round(msTotal / 10 ** (3 - decimals)) * 10 ** (3 - decimals)
  const h = Math.floor(rounded / 3_600_000)
  const m = Math.floor((rounded % 3_600_000) / 60_000)
  const s = ((rounded % 60_000) / 1000).toFixed(decimals).padStart(decimals ? decimals + 3 : 2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`
}

export const gap = (n: number) => (n >= 60_000 ? `+${lapTime(n)}` : `+${(n / 1000).toFixed(3)}`)

export const date = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString('en-US', {
    day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC',
  })

/** Break a one-line statement before its main clauses, leaving anything in parentheses alone. */
export function formatSql(sql: string) {
  if (sql.includes('\n')) return sql
  const clause = /^ (?=(FROM|WHERE|GROUP BY|WINDOW|ORDER BY|LIMIT) )/
  let depth = 0
  let out = ''
  for (let i = 0; i < sql.length; i++) {
    const c = sql[i]
    if (c === '(') depth++
    if (c === ')') depth--
    out += depth === 0 && clause.test(sql.slice(i, i + 12)) ? '\n' : c
  }
  return out
}

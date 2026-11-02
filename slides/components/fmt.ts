// Shared formatting + data access. All numbers come from data/results.json,
// which scripts/prepare_demo_artifacts.py generates from REAL run files.
import data from '../data/results.json'

export const results: any = data

export function run(key: string): any | null {
  return (results.runs && results.runs[key]) || null
}

export function fmt(v: any, kind = 'pct'): string {
  if (v === null || v === undefined) return '—'
  if (kind === 'pct') return `${(v * 100).toFixed(1)}%`
  if (kind === 'ms') return `${(v / 1000).toFixed(1)} s`
  if (kind === 'usd') return `$${Number(v).toFixed(5)}`
  if (kind === 'int') return `${Math.round(v)}`
  return String(v)
}

export const provLabel: Record<string, string> = {
  live: 'LIVE RUN',
  cache: 'RECORDED REAL RUN',
  mixed: 'RECORDED REAL RUN (MIXED)',
  none: 'NO RESPONSES',
}

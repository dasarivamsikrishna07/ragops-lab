<script setup lang="ts">
import { fmt, run, provLabel } from './fmt'
const props = withDefaults(defineProps<{ keys?: string[]; rows?: string[]; compact?: boolean }>(), {
  keys: () => ['A', 'B', 'C'],
  rows: () => ['passed', 'correctness', 'abstention_accuracy', 'critical_failed', 'recall_at_k', 'mrr', 'legacy_contamination_cases'],
})
const LABELS: Record<string, [string, string]> = {
  passed: ['Cases passed (of 28)', 'int'],
  correctness: ['Correctness', 'pct'],
  abstention_accuracy: ['Abstention accuracy', 'pct'],
  critical_failed: ['Outdated-policy traps failed (of 4)', 'int'],
  recall_at_k: ['Recall@k', 'pct'],
  precision_at_k: ['Precision@k', 'pct'],
  mrr: ['MRR', 'num'],
  legacy_contamination_cases: ['Answers using superseded 2025 values', 'int'],
  judge_faithfulness: ['Judge faithfulness', 'pct'],
  input_tokens_per_case: ['Input tokens / case', 'int'],
  generation_cost_per_case_usd: ['Gen. cost / case', 'usd'],
  generation_latency_p50_ms: ['p50 latency', 'ms'],
  generation_latency_p95_ms: ['p95 latency', 'ms'],
  error_rate: ['Error rate', 'pct'],
}
const NAMES: Record<string, string> = { A: 'A · Baseline', B: 'B · Improved', C: 'C · Cost-cut' }
function cell(k: string, m: string) {
  const r = run(k)
  if (!r) return 'pending'
  const v = r.summary[m]
  const kind = LABELS[m]?.[1] || 'pct'
  return kind === 'num' ? (v === null ? '—' : Number(v).toFixed(2)) : fmt(v, kind)
}
</script>
<template>
  <table class="abc" :class="{ compact: props.compact }">
    <thead>
      <tr>
        <th></th>
        <th v-for="k in props.keys" :key="k" :class="'col-' + k">
          {{ NAMES[k] }}<br /><span class="prov">{{ run(k) ? provLabel[run(k).provenance] : 'not yet measured' }}</span>
        </th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="m in props.rows" :key="m">
        <td class="rowlabel">{{ LABELS[m]?.[0] || m }}</td>
        <td v-for="k in props.keys" :key="k" :class="['col-' + k, { pending: !run(k) }]">{{ cell(k, m) }}</td>
      </tr>
    </tbody>
  </table>
</template>

<script setup lang="ts">
import { fmt, run } from './fmt'
const props = withDefaults(defineProps<{ m: string; kind?: string; label?: string; from?: string; to?: string }>(),
  { kind: 'pct', from: 'A', to: 'B' })
const a = run(props.from)
const b = run(props.to)
</script>
<template>
  <div class="metric">
    <div class="delta">
      <span>{{ a ? fmt(a.summary[m], kind) : 'pending' }}</span>
      <span class="arrow">&rarr;</span>
      <span class="pink">{{ b ? fmt(b.summary[m], kind) : 'pending' }}</span>
    </div>
    <div class="metric-label">{{ label || m }} ({{ from }} &rarr; {{ to }})</div>
  </div>
</template>

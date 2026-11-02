<script setup lang="ts">
import { computed } from 'vue'
import { results } from './fmt'
// brief   = hide case-ID lists (keep rule results)
// minimal = hide the rule list entirely (title + reason only)
const props = defineProps<{ k: string; brief?: boolean; minimal?: boolean }>()
const g = computed(() => results.gates?.[props.k] || null)
</script>
<template>
  <div v-if="g" class="gatebox" :class="g.decision">
    <div class="gate-title">RELEASE GATE: {{ g.decision }}</div>
    <div class="gate-cand">candidate {{ g.candidate }}</div>
    <ul v-if="!minimal" class="gate-rules">
      <li v-for="r in g.rules" :key="r.id" :class="r.status">
        <b>{{ r.status === 'not_evaluated' ? 'N/A' : r.status }}</b> — {{ r.title }}
        <span v-if="!brief && r.status === 'FAIL' && r.cases.length" class="gate-cases">({{ r.cases.join(', ') }})</span>
      </li>
    </ul>
    <div v-for="x in g.reasons" :key="x" class="gate-reason">{{ x }}</div>
  </div>
  <div v-else class="gatebox pending">Gate result pending (run configuration {{ k }} live first)</div>
</template>

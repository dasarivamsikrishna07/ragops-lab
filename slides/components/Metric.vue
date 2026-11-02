<script setup lang="ts">
import { computed } from 'vue'
import { fmt, run } from './fmt'
const props = defineProps<{ k: string; m: string; kind?: string; label?: string }>()
const r = computed(() => run(props.k))
const value = computed(() => (r.value ? fmt(r.value.summary[props.m], props.kind || 'pct') : 'pending'))
</script>
<template>
  <div class="metric">
    <div class="metric-value" :class="{ pending: !r }">{{ value }}</div>
    <div class="metric-label">{{ label || m }}</div>
  </div>
</template>

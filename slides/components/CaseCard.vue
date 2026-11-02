<script setup lang="ts">
import { computed } from 'vue'
import { run, provLabel } from './fmt'
const props = defineProps<{ k: string; id: string; short?: boolean }>()
const r = computed(() => run(props.k))
const c = computed(() => r.value?.cases?.[props.id] || null)
</script>
<template>
  <div v-if="c" class="case" :class="c.passed ? 'ok' : 'bad'">
    <div class="case-head">
      <span class="tag">{{ id }}</span>
      <span class="tag" :class="c.passed ? 'tag-ok' : 'tag-bad'">{{ c.passed ? 'PASS' : 'FAIL' }}</span>
      <span class="tag tag-prov">{{ provLabel[r.provenance] }} · {{ r.run_id }}</span>
    </div>
    <div class="case-q">“{{ c.question }}”</div>
    <div class="case-a">{{ c.answer }}</div>
    <div v-if="!short" class="case-meta">
      retrieved: <b v-for="(s, i) in c.retrieved" :key="i" class="sid" :class="{ legacy: s.startsWith('APX') }">{{ s }}</b>
      · cited: <b v-for="s in c.citations" :key="s" class="sid" :class="{ legacy: s.startsWith('APX') }">{{ s }}</b>
      <span v-if="c.judge"> · judge faithfulness: <b>{{ c.judge }}</b></span>
    </div>
  </div>
  <div v-else class="case pendingcase">{{ id }} on config {{ k }} — pending live run</div>
</template>

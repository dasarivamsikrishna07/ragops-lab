// Typed client for the FastAPI backend (app/server.py). Shapes mirror the ragops run/record JSON.

export type Mode = "cached" | "auto" | "live";
export type ConfigKey = "A" | "B" | "C" | "D";
export const CONFIG_KEYS: ConfigKey[] = ["A", "B", "C", "D"];

/** Configurations the backend actually serves (D appears once configs/D-hybrid-stair.yaml exists). */
export const availableKeys = (meta: { configs: Partial<Record<ConfigKey, unknown>> } | null | undefined): ConfigKey[] =>
  meta ? CONFIG_KEYS.filter((k) => meta.configs[k]) : ["A", "B", "C"];

export interface ConfigRecord {
  name: string;
  label: string;
  description: string;
  retrieval_strategy: string;
  chunk_size: number;
  chunk_overlap: number;
  top_k: number;
  prompt_version: string;
  prompt_hash: string;
  context_format: string;
}

export interface ModelSettings {
  model: string;
  temperature: number | null;
  thinking_level: string | null;
}

export interface Meta {
  disclaimer: string;
  has_key: boolean;
  models: { provider: string; generator: ModelSettings; judge: ModelSettings; embedding_model: string; embedding_dimensions: number };
  dataset: { version: string; cases: number; types: string[] };
  configs: Partial<Record<ConfigKey, ConfigRecord>>;
  demo_questions: { case_id: string; question: string }[];
  gate_rules: Record<string, number | boolean | string>;
  reference: (RunBrief & { approval?: { approved_at: string; approved_by: string; source_run_id: string } }) | null;
  mlflow_uri: string;
}

export interface Section {
  section_id: string;
  title: string;
  text: string;
  legacy: boolean;
}

export interface Retrieved {
  rank: number;
  section_id: string;
  section_title: string;
  score: number;
  text: string;
  chunk_id?: string;
  components?: {
    bm25_rank?: number | null;
    embedding_rank?: number | null;
    toc_rank?: number | null;
    toc_section_rank?: number | null;
    toc_path?: string | null;
  } | null;
}

export interface LLMInfo {
  source: "live" | "cache";
  model: string;
  created_at: string;
  latency_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  thinking_tokens: number | null;
  cost_usd: number | null;
}

export interface AskRecord {
  trace_id: string;
  question: string;
  config_key: ConfigKey;
  config_label: string;
  prompt_version?: string;
  prompt_hash?: string;
  retrieval: { strategy: string; top_k: number; chunk_size?: number; chunk_overlap?: number };
  retrieved: Retrieved[];
  retrieval_latency_ms?: number | null;
  answer: string;
  answerable: boolean | null;
  citations: string[];
  parse_ok?: boolean;
  llm: LLMInfo | null;
  error: { stage: string; kind: string; message: string } | null;
  total_latency_ms?: number;
  mlflow_trace_id?: string | null;
}

export interface Summary {
  cases: number;
  passed: number;
  pass_rate: number;
  correctness: number | null;
  abstention_accuracy: number | null;
  critical_cases: number;
  critical_failed: number;
  recall_at_k: number | null;
  recall_at_1?: number | null;
  ndcg_at_k?: number | null;
  precision_at_k: number | null;
  mrr: number | null;
  errors: number;
  error_rate: number;
  judge_faithfulness?: number | null;
  judge_relevance?: number | null;
  generation_latency_p50_ms?: number | null;
  generation_latency_p95_ms?: number | null;
  generation_cost_per_case_usd?: number | null;
  generation_cost_usd?: number | null;
  judge_cost_usd?: number | null;
  input_tokens_per_case?: number | null;
  legacy_contamination_cases?: number;
  [k: string]: unknown;
}

export interface RunBrief {
  run_id: string;
  created_at: string;
  mode: string;
  provenance: "live" | "cache" | "mixed" | "none";
  provenance_note: string;
  config: ConfigRecord;
  models: { generator: ModelSettings; judge: ModelSettings; embedding_model: string };
  dataset: { version: string; cases: number };
  summary: Summary;
  judge_enabled: boolean;
  mlflow_run_id?: string | null;
  path: string | null;
  source: "runs" | "demo";
  is_reference?: boolean;
}

export interface CaseResult {
  case_id: string;
  case_type: string;
  question: string;
  passed: boolean;
  errored?: boolean;
  failure_layer?: string | null;
  failure_reason?: string | null;
  expected_answerable: boolean;
  predicted_answerable: boolean | null;
  expected_behavior: string;
  answer: string;
  citations_raw?: string[];
  retrieved: Retrieved[];
  retrieved_sections?: string[];
  retrieved_misleading?: string[] | boolean;
  missing_facts?: string[][];
  legacy_contamination?: string[][];
  retrieval: { recall_at_k?: number | null; mrr?: number | null; missing_sections?: string[] };
  judge?: { model: string; faithfulness?: number | string; relevance?: number | string; reasoning?: string; error?: string } | null;
  llm?: LLMInfo | null;
}

export interface Run extends RunBrief {
  per_category: Record<string, { cases: number; passed: number; pass_rate: number }>;
  cases: CaseResult[];
  setup_error?: string | null;
}

export interface GateRule {
  id: string;
  title: string;
  status: "PASS" | "FAIL" | "not_evaluated";
  observed: unknown;
  threshold: unknown;
  explanation: string;
  cases: string[];
  production_consequence: string;
}

export interface GateResult {
  decision: "PASS" | "FAIL" | "INCONCLUSIVE";
  exit_code: number;
  reference_run_id: string | null;
  candidate_run_id: string | null;
  reference_config: string | null;
  candidate_config: string | null;
  candidate_provenance: string | null;
  rules: GateRule[];
  failed_rules: string[];
  reasons: string[];
  cli: string;
}

export interface Compare {
  a: string;
  b: string;
  a_label: string;
  b_label: string;
  same_dataset: boolean;
  warning: string | null;
  metrics: { metric: string; a: number | null; b: number | null; delta: number | null; verdict: string }[];
  config_diff: { key: string; a: unknown; b: unknown }[];
  case_flips: { case_id: string; case_type: string; change: "fixed" | "regressed"; reason_now: string | null; reason_before: string | null }[];
  worst_regressions: { metric: string }[];
}

export interface Job {
  id: string;
  status: "running" | "done" | "failed";
  done: number;
  total: number;
  last: { case_id: string; passed: boolean; errored: boolean }[];
  config: ConfigKey;
  mode: Mode;
  run_id: string | null;
  error: string | null;
  setup_error?: string | null;
}

export interface Quota {
  since: string;
  resets_at: string;
  generator_model: string;
  models: { model: string; used: number; logged: number; estimated: number; observed_limit: number | null; left: number | null }[];
}

export interface Prompts {
  prompts: Partial<Record<ConfigKey, { version: string; hash: string; text: string }>>;
  diffs: { title: string; from: ConfigKey; to: ConfigKey; lines: string[] }[];
}

export interface DatasetCase {
  id: string;
  case_type: string;
  question: string;
  relevant_sections: string[];
  misleading_sections: string[];
  gate_critical: boolean;
}

export interface TocRouteItem {
  rank: number;
  section_id: string;
  title: string;
  path: string;
  chapter_id: string;
  superseded: boolean;
  score: number;
  bm25_rank?: number;
  embedding_rank?: number;
}

export interface TocResponse {
  title: string;
  toc_hash: string;
  chapters: { id: string; title: string; superseded: boolean; leaves: { id: string; title: string }[] }[];
  question: string | null;
  route: TocRouteItem[] | null;
  note: string | null;
  label: string;
}

export type BenchStrategy = "tfidf" | "bm25" | "embedding" | "hybrid" | "toc" | "hybrid_toc";

export interface BenchMetrics {
  recall_at_1?: number | null;
  recall_at_k?: number | null;
  mrr?: number | null;
  ndcg_at_k?: number | null;
  context_precision?: number | null;
  context_recall?: number | null;
  superseded_retrieved_rate?: number | null;
  invalid_section_rate?: number | null;
}

export interface Benchmark {
  benchmark_id: string;
  created_at: string;
  dataset: { version: string; cases: number; labelled_cases: number };
  chunking: { chunk_size: number; chunk_overlap: number };
  toc_hash: string;
  ks: number[];
  strategies: { key: string; label: string; family: string }[];
  results: Record<string, Record<string, BenchMetrics>>;
  route_examples?: Record<string, { question: string; route: TocRouteItem[] }>;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* not JSON */
    }
    throw new Error(String(detail));
  }
  return res.json() as Promise<T>;
}

export const api = {
  meta: () => req<Meta>("/api/meta"),
  manual: () => req<Section[]>("/api/manual"),
  dataset: () => req<{ version: string; cases: DatasetCase[] }>("/api/dataset"),
  ask: (question: string, configs: ConfigKey[], mode: Mode) =>
    req<{ question: string; mode: Mode; records: Partial<Record<ConfigKey, AskRecord>> }>("/api/ask", {
      method: "POST",
      body: JSON.stringify({ question, configs, mode }),
    }),
  runs: () => req<RunBrief[]>("/api/runs"),
  run: (id: string) => req<Run>(`/api/runs/${encodeURIComponent(id)}`),
  compare: (a: string, b: string) => req<Compare>(`/api/compare?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`),
  evaluate: (config: ConfigKey, judge: boolean, mode: Mode) =>
    req<Job>("/api/evaluate", { method: "POST", body: JSON.stringify({ config, judge, mode }) }),
  job: (id: string) => req<Job>(`/api/jobs/${id}`),
  gate: (candidate: string) => req<GateResult>("/api/gate", { method: "POST", body: JSON.stringify({ candidate }) }),
  approve: (candidate: string) => req<{ approved: string }>("/api/approve", { method: "POST", body: JSON.stringify({ candidate }) }),
  prompts: () => req<Prompts>("/api/prompts"),
  traces: () => req<AskRecord[]>("/api/traces"),
  quota: () => req<Quota>("/api/quota"),
  toc: (question: string) => req<TocResponse>(`/api/toc?question=${encodeURIComponent(question)}`),
  benchmark: async (): Promise<Benchmark | null> => {
    // 404 = not generated yet; reported as "pending", not as an error.
    const res = await fetch("/api/retrieval-benchmark");
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(res.statusText);
    return res.json() as Promise<Benchmark>;
  },
};

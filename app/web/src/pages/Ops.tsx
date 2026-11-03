import { motion } from "motion/react";
import { Activity, ChevronDown, Cpu, FileDiff, GitCommitVertical, History, RefreshCw, Telescope } from "lucide-react";
import { useEffect, useState } from "react";
import { api, availableKeys, type AskRecord, type Prompts } from "../api";
import { Badge, Button, Card, SeriesDot } from "../components/ui";
import { configKeyOf, cx, ms, shortDate, usd, verdictOf } from "../lib";
import { useStore } from "../store";
import { ProvenanceTag } from "./Evaluate";

function DiffView({ lines }: { lines: string[] }) {
  return (
    <pre className="font-mono text-[0.8rem] leading-relaxed rounded-xl bg-surface-2 border border-line p-3 overflow-x-auto scroll-thin whitespace-pre-wrap">
      {lines.map((l, i) => {
        const cls = l.startsWith("+++") || l.startsWith("---") ? "text-muted" : l.startsWith("@@") ? "text-info" : l.startsWith("+") ? "text-pass bg-pass-soft" : l.startsWith("-") ? "text-fail bg-fail-soft" : "text-ink-2";
        return <div key={i} className={cx("px-1 rounded-sm", cls)}>{l || " "}</div>;
      })}
    </pre>
  );
}

function TraceRow({ t }: { t: AskRecord & { config?: string } }) {
  const [open, setOpen] = useState(false);
  const v = verdictOf(t);
  const k = configKeyOf(String(t.config ?? t.config_key ?? "B"));
  return (
    <div className="border-b border-line/60">
      <button onClick={() => setOpen(!open)} className="w-full min-w-0 flex items-center gap-3 py-2.5 text-left cursor-pointer hover:bg-surface-2 px-2 rounded-lg">
        <SeriesDot k={k} />
        <span className="font-mono text-[0.78rem] text-muted w-24 shrink-0">{t.trace_id}</span>
        <span className="text-ink text-[0.9rem] truncate flex-1">{t.question}</span>
        <Badge tone={v === "legacy" || v === "error" ? "fail" : v === "declined" ? "warn" : "accent"}>{v === "legacy" ? "2025-policy answer" : v}</Badge>
        <Badge tone={t.llm?.source === "live" ? "pass" : "info"}>{t.llm?.source ?? "—"}</Badge>
        <span className="text-[0.8rem] text-muted tabular w-16 text-right">{ms(t.total_latency_ms)}</span>
        <ChevronDown size={16} className={cx("text-muted transition-transform", open && "rotate-180")} />
      </button>
      {open && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="grid md:grid-cols-2 gap-3 px-2 pb-3">
          <div className="rounded-xl bg-surface-2 p-3 text-[0.85rem] space-y-1">
            <div className="text-muted">Answer</div>
            <div className="text-ink">{t.answer || "—"}</div>
            <div className="text-muted mt-2">Citations: <span className="font-mono text-ink">{t.citations.join(", ") || "none"}</span></div>
            {t.error && <div className="text-fail">Error: {t.error.stage} · {t.error.kind} · {t.error.message}</div>}
          </div>
          <div className="rounded-xl bg-surface-2 p-3 text-[0.8rem] font-mono text-ink-2 space-y-0.5 break-all">
            <div>prompt {t.prompt_version} · {t.prompt_hash}</div>
            <div>retrieval {t.retrieval?.strategy} k={t.retrieval?.top_k}</div>
            <div>retrieved {t.retrieved.map((r) => r.section_id).join(", ")}</div>
            {t.llm && <div>model {t.llm.model} · {t.llm.input_tokens}/{t.llm.output_tokens} tokens · {usd(t.llm.cost_usd)}</div>}
            {t.llm && <div>response recorded {shortDate(t.llm.created_at)}</div>}
            {t.mlflow_trace_id && <div>mlflow {t.mlflow_trace_id}</div>}
          </div>
        </motion.div>
      )}
    </div>
  );
}

export default function OpsPage() {
  const { meta, runs, quota, refreshQuota, tab } = useStore();
  const [prompts, setPrompts] = useState<Prompts | null>(null);
  const [traces, setTraces] = useState<AskRecord[]>([]);
  const [diff, setDiff] = useState(0);

  const loadTraces = () => api.traces().then(setTraces).catch(() => setTraces([]));
  useEffect(() => {
    api.prompts().then(setPrompts).catch(() => undefined);
  }, []);
  useEffect(() => {
    if (tab === "ops") {
      loadTraces();
      refreshQuota();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  return (
    <div className="space-y-5">
      <div>
        <div className="text-[0.75rem] font-semibold uppercase tracking-[0.16em] text-accent mb-1 flex items-center gap-1.5"><Telescope size={14} /> LLMOps · version everything, trace every request</div>
        <h1 className="text-[1.6rem] font-bold tracking-tight text-ink">Operations</h1>
      </div>

      <div className="grid xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] gap-5">
        <Card className="p-5">
          <div className="font-semibold text-ink mb-3 flex items-center gap-2"><Cpu size={17} /> Versions in play</div>
          <div className="overflow-x-auto">
            <table className="w-full text-[0.88rem]">
              <thead>
                <tr className="text-left text-[0.72rem] uppercase tracking-wider text-muted border-b border-line">
                  <th className="py-2 pr-3 font-semibold">Config</th><th className="py-2 pr-3 font-semibold">Retrieval</th>
                  <th className="py-2 pr-3 font-semibold">Chunk / overlap</th><th className="py-2 pr-3 font-semibold">top_k</th>
                  <th className="py-2 pr-3 font-semibold">Prompt</th><th className="py-2 font-semibold">Context</th>
                </tr>
              </thead>
              <tbody>
                {meta && availableKeys(meta).map((k) => {
                  const c = meta.configs[k]!;
                  return (
                    <tr key={k} className="border-b border-line/60">
                      <td className="py-2.5 pr-3"><span className="inline-flex items-center gap-2 font-semibold text-ink"><SeriesDot k={k} />{c.label}</span></td>
                      <td className="py-2.5 pr-3 font-mono text-ink-2">{c.retrieval_strategy}</td>
                      <td className="py-2.5 pr-3 font-mono text-ink-2 tabular">{c.chunk_size} / {c.chunk_overlap}</td>
                      <td className="py-2.5 pr-3 font-mono text-ink-2 tabular">{c.top_k}</td>
                      <td className="py-2.5 pr-3 font-mono text-ink-2">{c.prompt_version} <span className="text-muted text-[0.75rem]">{c.prompt_hash}</span></td>
                      <td className="py-2.5 font-mono text-ink-2">{c.context_format}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {meta && (
            <div className="text-[0.82rem] text-muted mt-3">
              Generator <b className="text-ink-2">{meta.models.generator.model}</b> (thinking {meta.models.generator.thinking_level ?? "default"}, temperature {meta.models.generator.temperature ?? "provider default"})
              · Judge <b className="text-ink-2">{meta.models.judge.model}</b> · Embeddings <b className="text-ink-2">{meta.models.embedding_model}</b> ({meta.models.embedding_dimensions}d)
            </div>
          )}
        </Card>

        <Card className="p-5">
          <div className="font-semibold text-ink mb-1 flex items-center gap-2"><Activity size={17} /> Free-tier quota (today)</div>
          {quota ? (
            <>
              <div className="text-[0.8rem] text-muted mb-3">Resets {shortDate(quota.resets_at)} (midnight Pacific). Limits are observed, approximate — a 429 error is the truth.</div>
              <div className="space-y-3">
                {quota.models.map((m) => {
                  const frac = m.observed_limit ? Math.min(1, m.used / m.observed_limit) : 0;
                  return (
                    <div key={m.model}>
                      <div className="flex items-center text-[0.86rem] mb-1">
                        <span className="font-mono text-ink">{m.model}</span>
                        {m.model === quota.generator_model && <Badge tone="accent" className="ml-2">generator</Badge>}
                        <span className="ml-auto text-ink-2 tabular">{m.used} used{m.observed_limit ? ` / ~${m.observed_limit}` : ""}</span>
                      </div>
                      <div className="h-2 rounded-full bg-surface-3 overflow-hidden">
                        <motion.div className="h-full rounded-full" initial={{ width: 0 }} animate={{ width: `${frac * 100}%` }}
                          style={{ background: frac > 0.85 ? "var(--fail)" : frac > 0.6 ? "var(--warn)" : "var(--pass)" }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          ) : <div className="text-muted">Unavailable.</div>}
        </Card>
      </div>

      {prompts && (
        <Card className="p-5">
          <div className="flex items-center gap-3 mb-3">
            <div className="font-semibold text-ink flex items-center gap-2"><FileDiff size={17} /> Prompt versions</div>
            <div className="flex gap-1.5">
              {prompts.diffs.map((d, i) => (
                <button key={d.title} onClick={() => setDiff(i)}
                  className={cx("rounded-full border px-3 py-1 text-[0.82rem] cursor-pointer", diff === i ? "border-accent bg-accent-soft text-ink" : "border-line text-ink-2 hover:text-ink")}>
                  {d.title}
                </button>
              ))}
            </div>
          </div>
          <DiffView lines={prompts.diffs[diff].lines} />
        </Card>
      )}

      <div className="grid xl:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] gap-5">
        <Card className="p-5">
          <div className="font-semibold text-ink mb-3 flex items-center gap-2"><History size={17} /> Experiment history</div>
          <div className="relative pl-5">
            <div className="absolute left-[7px] top-1 bottom-1 w-px bg-line-strong" />
            {[...runs].sort((a, b) => (a.created_at < b.created_at ? 1 : -1)).map((r) => {
              const k = configKeyOf(r.config.name);
              return (
                <div key={r.run_id} className="relative pb-4">
                  <span className="absolute -left-[18px] top-1.5"><GitCommitVertical size={16} style={{ color: `var(--series-${k.toLowerCase()})` }} /></span>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-ink">{r.config.label}</span>
                    <span className="text-ink tabular font-semibold">{r.summary.passed}/{r.summary.cases}</span>
                    <ProvenanceTag p={r.provenance} />
                    {r.is_reference && <Badge tone="accent">reference</Badge>}
                  </div>
                  <div className="text-[0.78rem] text-muted font-mono">{r.run_id} · {shortDate(r.created_at)} · prompt {r.config.prompt_version} · {r.summary.errors} errors
                    {r.mlflow_run_id ? ` · mlflow ${r.mlflow_run_id.slice(0, 8)}` : ""}</div>
                </div>
              );
            })}
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center mb-1">
            <div className="font-semibold text-ink flex items-center gap-2"><Telescope size={17} /> Request traces</div>
            <Button variant="ghost" className="ml-auto py-1.5 px-3 text-[0.82rem]" icon={<RefreshCw size={14} />} onClick={loadTraces}>Refresh</Button>
          </div>
          <div className="text-[0.82rem] text-muted mb-3">A trace answers “what exactly happened on THIS request?”. Evaluation answers “is the system good enough?”. Monitoring watches trends.</div>
          {traces.length === 0 ? (
            <div className="text-muted text-[0.9rem] py-4">No traces yet — ask a question in Act 1.</div>
          ) : (
            <div className="max-h-[520px] overflow-y-auto scroll-thin">{traces.map((t) => <TraceRow key={t.trace_id} t={t} />)}</div>
          )}
        </Card>
      </div>
    </div>
  );
}

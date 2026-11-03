import { AnimatePresence, motion } from "motion/react";
import { Ban, ChevronDown, CircleCheck, Clock, Coins, Database, Radio, Rocket, Search, ShieldAlert, Sparkles, TriangleAlert, Type } from "lucide-react";
import { useState } from "react";
import { api, availableKeys, type AskRecord, type ConfigKey } from "../api";
import { TocRoutePanel } from "../components/TocRoute";
import { Badge, Button, Card, ErrorNote, SectionChip, SeriesDot } from "../components/ui";
import { cx, ms, shortDate, usd, verdictOf, type Verdict } from "../lib";
import { useStore } from "../store";

const VERDICT: Record<Verdict, { label: string; tone: "pass" | "fail" | "warn" | "accent"; icon: React.ReactNode; blurb: string }> = {
  answered: { label: "Answered", tone: "accent", icon: <CircleCheck size={16} />, blurb: "Gave an answer — check its evidence" },
  declined: { label: "Declined", tone: "warn", icon: <Ban size={16} />, blurb: "Said the handbook does not support an answer" },
  legacy: { label: "Answered from the 2025 policy", tone: "fail", icon: <ShieldAlert size={16} />, blurb: "Used a superseded policy" },
  error: { label: "Error", tone: "fail", icon: <TriangleAlert size={16} />, blurb: "No usable answer" },
};

function ProvenanceBadge({ rec }: { rec: AskRecord }) {
  if (!rec.llm) return <Badge tone="fail">No response</Badge>;
  if (rec.llm.source === "live") return <Badge tone="pass" icon={<Radio size={12} />}>Live API call</Badge>;
  return (
    <Badge tone="info" icon={<Database size={12} />} className="normal-case tracking-normal">
      Recorded real response · {shortDate(rec.llm.created_at)}
    </Badge>
  );
}

function EvidenceList({ rec }: { rec: AskRecord }) {
  const { openManual } = useStore();
  const max = Math.max(...rec.retrieved.map((r) => r.score), 1e-9);
  const [open, setOpen] = useState<number | null>(null);
  return (
    <div className="space-y-1.5">
      {rec.retrieved.map((r, i) => {
        const legacy = r.section_id.startsWith("APX");
        const expanded = open === i;
        return (
          <motion.div
            key={`${r.rank}-${r.chunk_id ?? r.section_id}`}
            initial={{ opacity: 0, x: -6 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: 0.35 + i * 0.06 }}
            className={cx("rounded-lg border px-3 py-2", legacy ? "border-fail/45 bg-fail-soft" : "border-line bg-surface-2")}
          >
            <div className="flex items-center gap-2">
              <span className="text-muted text-[0.78rem] w-5 tabular">#{r.rank}</span>
              <SectionChip id={r.section_id} onClick={() => openManual(r.section_id)} />
              <span className="text-[0.85rem] text-ink-2 truncate flex-1" title={r.section_title}>{r.section_title}</span>
              {legacy && <Badge tone="fail">2025</Badge>}
              {r.components?.toc_rank != null && (
                <span className="hidden sm:inline-flex items-center gap-1 font-mono text-[0.68rem] text-muted shrink-0" title="Rank of this chunk in each list fused by RRF: BM25 · embeddings · ToC route">
                  <span className="rounded bg-surface-3 px-1">BM25 {r.components.bm25_rank ?? "—"}</span>
                  <span className="rounded bg-surface-3 px-1">Emb {r.components.embedding_rank ?? "—"}</span>
                  <span className="rounded bg-surface-3 px-1 text-ink-2">ToC {r.components.toc_rank}</span>
                </span>
              )}
              <div className="w-16 h-1.5 rounded-full bg-surface-3 overflow-hidden shrink-0" title={`score ${r.score.toFixed(3)}`}>
                <motion.div
                  className="h-full rounded-full"
                  style={{ background: legacy ? "var(--fail)" : "var(--accent)" }}
                  initial={{ width: 0 }}
                  animate={{ width: `${(r.score / max) * 100}%` }}
                  transition={{ delay: 0.45 + i * 0.06, duration: 0.5 }}
                />
              </div>
              <button
                className="text-muted hover:text-ink p-0.5 cursor-pointer"
                aria-label={expanded ? "Hide passage" : "Show passage"}
                onClick={() => setOpen(expanded ? null : i)}
              >
                <ChevronDown size={16} className={cx("transition-transform", expanded && "rotate-180")} />
              </button>
            </div>
            <AnimatePresence initial={false}>
              {expanded && (
                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                  <p className="text-[0.86rem] text-ink-2 leading-relaxed pt-2">{r.text}</p>
                  {r.components && (r.components.bm25_rank != null || r.components.embedding_rank != null) && (
                    <p className="text-[0.75rem] text-muted mt-1 font-mono">
                      score {r.score.toFixed(3)} · BM25 rank {r.components.bm25_rank ?? "—"} · embedding rank {r.components.embedding_rank ?? "—"}
                      {r.components.toc_rank != null && <> · ToC rank {r.components.toc_rank}</>}
                    </p>
                  )}
                  {r.components?.toc_path && (
                    <p className="text-[0.75rem] text-muted mt-0.5">ToC path: {r.components.toc_path}</p>
                  )}
                </motion.div>
              )}
            </AnimatePresence>
          </motion.div>
        );
      })}
    </div>
  );
}

function AnswerCard({ k, rec, index, compact }: { k: ConfigKey; rec: AskRecord; index: number; compact: boolean }) {
  const { openManual, meta } = useStore();
  const v = verdictOf(rec);
  const vd = VERDICT[v];
  const cfg = meta?.configs[k];
  const usesLegacy = rec.retrieved.some((r) => r.section_id.startsWith("APX"));
  const usesToc = rec.retrieval.strategy === "toc" || rec.retrieval.strategy === "hybrid_toc";
  return (
    <motion.div
      initial={{ opacity: 0, y: 24, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ delay: index * 0.12, type: "spring", stiffness: 260, damping: 26 }}
    >
      <Card className={cx("p-5 h-full flex flex-col gap-4 relative overflow-hidden", v === "legacy" && "border-fail/60 legacy-glow")}>
        <div className="absolute left-0 top-0 bottom-0 w-1.5" style={{ background: `var(--series-${k.toLowerCase()})` }} />
        <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
          <div>
            <div className="flex items-center gap-2 text-[1.15rem] font-semibold text-ink whitespace-nowrap">
              <SeriesDot k={k} size={11} /> {rec.config_label}
            </div>
            {cfg && (
              <div className="text-[0.8rem] text-muted mt-0.5 font-mono whitespace-nowrap">
                {cfg.retrieval_strategy} · k={cfg.top_k} · prompt {cfg.prompt_version}
              </div>
            )}
          </div>
          <ProvenanceBadge rec={rec} />
        </div>

        <motion.div
          initial={{ scale: 0.6, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ delay: 0.2 + index * 0.12, type: "spring", stiffness: 420, damping: 18 }}
          className="flex items-center gap-2.5 flex-wrap"
        >
          <Badge big tone={vd.tone} icon={vd.icon}>{vd.label}</Badge>
          <span className="text-[0.85rem] text-muted">{vd.blurb}</span>
        </motion.div>

        {v === "error" && rec.error ? (
          <ErrorNote>
            <b>{rec.error.stage} failed</b> — {rec.error.kind}: {rec.error.message}
            {(rec.error.kind === "missing_credentials" || rec.error.kind === "cache_miss") && (
              <div className="mt-1 text-ink-2">No recorded response for this exact question and config. Pick a demo question, or switch to Auto / Live.</div>
            )}
          </ErrorNote>
        ) : (
          <div className={cx("text-[1.12rem] leading-relaxed text-ink", compact ? "" : "text-[1.25rem]")}>{rec.answer || <i className="text-muted">(empty)</i>}</div>
        )}

        {rec.citations.length > 0 && (
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-[0.8rem] font-semibold uppercase tracking-wider text-muted">Cites</span>
            {rec.citations.map((c) => <SectionChip key={c} id={c} onClick={() => openManual(c)} />)}
          </div>
        )}

        {rec.llm && (
          <div className="grid grid-cols-3 gap-2 text-[0.82rem]">
            <div className="rounded-lg bg-surface-2 px-3 py-2">
              <div className="flex items-center gap-1 text-muted"><Clock size={13} /> Latency{rec.llm.source === "cache" ? " (orig.)" : ""}</div>
              <div className="font-semibold text-ink tabular">{ms(rec.llm.latency_ms)}</div>
            </div>
            <div className="rounded-lg bg-surface-2 px-3 py-2">
              <div className="flex items-center gap-1 text-muted"><Type size={13} /> Tokens in / out</div>
              <div className="font-semibold text-ink tabular">{rec.llm.input_tokens ?? "—"} / {rec.llm.output_tokens ?? "—"}</div>
            </div>
            <div className="rounded-lg bg-surface-2 px-3 py-2">
              <div className="flex items-center gap-1 text-muted"><Coins size={13} /> Est. cost</div>
              <div className="font-semibold text-ink tabular">{usd(rec.llm.cost_usd)}</div>
            </div>
          </div>
        )}

        {usesToc && <TocRoutePanel question={rec.question} />}

        <div>
          <div className="flex items-center gap-2 mb-2 flex-wrap">
            <span className="text-[0.8rem] font-semibold uppercase tracking-wider text-muted">Retrieved evidence · {rec.retrieved.length} chunk{rec.retrieved.length === 1 ? "" : "s"}</span>
            {usesToc && rec.retrieved.some((r) => r.components?.toc_rank != null) && (
              <span className="text-[0.74rem] text-muted">RRF of BM25 + embeddings + ToC ranks</span>
            )}
            {usesLegacy && <span className="text-[0.78rem] text-fail font-medium flex items-center gap-1"><TriangleAlert size={13} /> includes superseded 2025 text</span>}
          </div>
          <EvidenceList rec={rec} />
        </div>

        <details className="mt-auto text-[0.78rem] text-muted group">
          <summary className="cursor-pointer select-none hover:text-ink">Under the hood</summary>
          <div className="font-mono mt-1.5 space-y-0.5 break-all">
            <div>prompt {rec.prompt_version} · {rec.prompt_hash}</div>
            <div>retrieval {rec.retrieval.strategy} · top_k {rec.retrieval.top_k} · chunk {rec.retrieval.chunk_size}/{rec.retrieval.chunk_overlap}</div>
            <div>trace {rec.trace_id}{rec.mlflow_trace_id ? ` · mlflow ${rec.mlflow_trace_id}` : ""}</div>
            {rec.llm && <div>model {rec.llm.model} · thinking tokens {rec.llm.thinking_tokens ?? "—"}</div>}
          </div>
        </details>
      </Card>
    </motion.div>
  );
}

const gridCls = (n: number) =>
  n === 3 ? "lg:grid-cols-3" : n === 2 || n === 4 ? "lg:grid-cols-2" : "grid-cols-1 max-w-[1100px]";

function LoadingCards({ keys }: { keys: ConfigKey[] }) {
  return (
    <div className={cx("grid gap-5", gridCls(keys.length))}>
      {keys.map((k) => (
        <Card key={k} className="p-5 space-y-4">
          <div className="flex items-center gap-2 text-ink-2 font-semibold"><SeriesDot k={k} /> Configuration {k}</div>
          <div className="flex items-center gap-2 text-[0.88rem] text-muted">
            <Search size={15} className="animate-pulse" /> Retrieving evidence · generating answer…
          </div>
          <div className="skeleton h-8 w-48" />
          <div className="skeleton h-5 w-full" />
          <div className="skeleton h-5 w-11/12" />
          <div className="skeleton h-5 w-3/4" />
          <div className="skeleton h-10 w-full" />
        </Card>
      ))}
    </div>
  );
}

export default function AskPage() {
  const { meta, mode, refreshQuota } = useStore();
  const KEYS = availableKeys(meta);
  const [question, setQuestion] = useState("");
  const [selected, setSelected] = useState<ConfigKey[]>(["A"]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ question: string; records: Partial<Record<ConfigKey, AskRecord>> } | null>(null);

  const toggle = (k: ConfigKey) =>
    setSelected((s) => (s.includes(k) ? (s.length > 1 ? s.filter((x) => x !== k) : s) : KEYS.filter((x) => s.includes(x) || x === k)));

  const ask = async (q = question) => {
    if (!q.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const r = await api.ask(q.trim(), selected, mode);
      setResult(r);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
      if (mode !== "cached") refreshQuota();
    }
  };

  const keys = result ? (KEYS.filter((k) => result.records[k]) as ConfigKey[]) : [];

  return (
    <div className="space-y-6">
      <Card className="p-6 relative overflow-hidden">
        <div className="absolute -right-24 -top-24 w-80 h-80 rounded-full opacity-40 blur-3xl pointer-events-none" style={{ background: "var(--accent-soft)" }} />
        <div className="relative grid lg:grid-cols-[1fr_auto] gap-6 items-start">
          <div>
            <div className="text-[0.75rem] font-semibold uppercase tracking-[0.16em] text-accent mb-1.5 flex items-center gap-1.5">
              <Sparkles size={14} /> Act 1 · Would you trust this answer?
            </div>
            <h1 className="text-[2rem] font-bold tracking-tight text-ink leading-tight">Ask the Nimbus HR assistant</h1>
            <form
              className="mt-4 flex gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                ask();
              }}
            >
              <input
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask anything about Nimbus HR policies…"
                aria-label="Question"
                className="flex-1 min-w-0 rounded-2xl bg-surface-2 border border-line-strong px-5 py-4 text-[1.2rem] text-ink placeholder:text-muted outline-none focus:border-accent focus:ring-4 focus:ring-accent-soft transition"
              />
              <Button type="submit" disabled={!question.trim() || loading} icon={<Rocket size={19} />} className="px-7 text-[1.05rem] rounded-2xl">
                {loading ? "Asking…" : "Ask"}
              </Button>
            </form>
            <div className="mt-3 flex flex-wrap gap-2">
              {meta?.demo_questions.map((d) => (
                <button
                  key={d.case_id}
                  onClick={() => {
                    setQuestion(d.question);
                  }}
                  className={cx(
                    "rounded-full border px-3.5 py-1.5 text-[0.86rem] transition-colors cursor-pointer text-left",
                    question === d.question ? "border-accent bg-accent-soft text-ink" : "border-line bg-surface-2 text-ink-2 hover:border-line-strong hover:text-ink",
                  )}
                  title={`Dataset case ${d.case_id}`}
                >
                  {d.question}
                </button>
              ))}
            </div>
          </div>

          <div className="lg:w-[380px]">
            <div className="text-[0.78rem] font-semibold uppercase tracking-wider text-muted mb-2">Configurations · pick one or compare</div>
            <div className="space-y-2">
              {KEYS.map((k) => {
                const cfg = meta?.configs[k];
                const on = selected.includes(k);
                return (
                  <button
                    key={k}
                    onClick={() => toggle(k)}
                    aria-pressed={on}
                    className={cx(
                      "w-full text-left rounded-xl border px-4 py-2.5 transition-all cursor-pointer flex items-center gap-3",
                      on ? "border-line-strong bg-surface-3" : "border-line bg-surface-2 opacity-70 hover:opacity-100",
                    )}
                  >
                    <span
                      className={cx("w-5 h-5 rounded-md border-2 grid place-items-center shrink-0 transition-colors")}
                      style={{ borderColor: `var(--series-${k.toLowerCase()})`, background: on ? `var(--series-${k.toLowerCase()})` : "transparent" }}
                    >
                      {on && <svg viewBox="0 0 12 12" className="w-3 h-3"><path d="M2 6.5l2.5 2.5L10 3.5" stroke="white" strokeWidth="2" fill="none" /></svg>}
                    </span>
                    <span className="flex-1 min-w-0">
                      <span className="block font-semibold text-ink">{cfg?.label ?? k}</span>
                      {cfg && <span className="block text-[0.78rem] text-muted font-mono">{cfg.retrieval_strategy} · k={cfg.top_k} · chunk {cfg.chunk_size} · prompt {cfg.prompt_version}</span>}
                    </span>
                  </button>
                );
              })}
            </div>
            <div className="flex gap-2 mt-2">
              <button className="text-[0.82rem] text-accent hover:underline cursor-pointer" onClick={() => setSelected([...KEYS])}>Compare all ({KEYS.join("·")})</button>
              <span className="text-muted">·</span>
              <span className="text-[0.82rem] text-muted">Mode: <b className="text-ink-2">{mode}</b></span>
            </div>
          </div>
        </div>
      </Card>

      {error && <ErrorNote>{error}</ErrorNote>}

      {loading ? (
        <LoadingCards keys={selected} />
      ) : result ? (
        <div>
          <div className="text-[0.85rem] text-muted mb-3">
            Question: <span className="text-ink font-medium">“{result.question}”</span>
          </div>
          <div className={cx("grid gap-5 items-stretch", gridCls(keys.length))}>
            {keys.map((k, i) => (
              <AnswerCard key={`${result.question}-${k}`} k={k} rec={result.records[k]!} index={i} compact={keys.length > 1} />
            ))}
          </div>
        </div>
      ) : (
        <div className="grid md:grid-cols-3 gap-4">
          {[
            { t: "1 · Retrieve", d: "Find the handbook sections that look relevant to the question.", icon: <Search size={18} /> },
            { t: "2 · Generate", d: "Gemini writes an answer using ONLY those sections, with citations.", icon: <Sparkles size={18} /> },
            { t: "3 · Judge it yourself", d: "Look at the evidence. Would you act on this answer?", icon: <ShieldAlert size={18} /> },
          ].map((s, i) => (
            <motion.div key={s.t} initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 * i }}>
              <Card className="p-5 h-full">
                <div className="w-9 h-9 rounded-xl grid place-items-center bg-accent-soft text-accent mb-3">{s.icon}</div>
                <div className="font-semibold text-ink">{s.t}</div>
                <div className="text-[0.92rem] text-ink-2 mt-1">{s.d}</div>
              </Card>
            </motion.div>
          ))}
        </div>
      )}
    </div>
  );
}

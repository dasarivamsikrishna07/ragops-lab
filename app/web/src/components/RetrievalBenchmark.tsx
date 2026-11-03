import { Hourglass, Layers } from "lucide-react";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, type BenchMetrics, type Benchmark } from "../api";
import { cx, pct, shortDate } from "../lib";
import { STAIR_LABEL } from "./TocRoute";
import { Card, ErrorNote, Segmented } from "./ui";

// Strategies that ARE a configuration's retriever reuse that configuration's series colour
// (tfidf = A, hybrid = B/C, hybrid_toc = D); the single-signal strategies are neutral context.
const STRATEGY_COLOR: Record<string, string> = {
  tfidf: "var(--series-a)",
  bm25: "var(--bench-neutral-1)",
  embedding: "var(--bench-neutral-2)",
  toc: "var(--bench-neutral-3)",
  hybrid: "var(--series-b)",
  hybrid_toc: "var(--series-d)",
};

type MetricKey = keyof BenchMetrics;
const METRICS: { key: MetricKey; label: (k: number) => string; kind: "pct" | "score"; higherBetter: boolean; chart: boolean }[] = [
  { key: "recall_at_1", label: () => "Recall@1", kind: "pct", higherBetter: true, chart: true },
  { key: "recall_at_k", label: (k) => `Recall@${k}`, kind: "pct", higherBetter: true, chart: true },
  { key: "mrr", label: () => "MRR", kind: "score", higherBetter: true, chart: true },
  { key: "ndcg_at_k", label: (k) => `nDCG@${k}`, kind: "score", higherBetter: true, chart: true },
  { key: "context_precision", label: () => "Context precision", kind: "pct", higherBetter: true, chart: true },
  { key: "superseded_retrieved_rate", label: () => "Superseded retrieved", kind: "pct", higherBetter: false, chart: false },
];

const fmt = (kind: "pct" | "score", v: number | null | undefined) =>
  v === null || v === undefined ? "—" : kind === "pct" ? pct(v) : v.toFixed(2);

function BenchTooltip({ active, payload, label }: { active?: boolean; payload?: { name: string; value: number; color: string; payload: { kind: "pct" | "score" } }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="card px-3 py-2 text-[0.85rem]">
      <div className="font-semibold text-ink mb-1">{label}</div>
      {payload.map((p) => (
        <div key={p.name} className="flex items-center gap-2 text-ink-2">
          <span className="w-2.5 h-2.5 rounded-sm" style={{ background: p.color }} /> {p.name}
          <span className="ml-auto pl-4 font-semibold text-ink tabular">{fmt(p.payload.kind, p.value)}</span>
        </div>
      ))}
    </div>
  );
}

export function RetrievalBenchmark() {
  const [bench, setBench] = useState<Benchmark | null | undefined>(undefined); // undefined = loading, null = pending
  const [error, setError] = useState<string | null>(null);
  const [k, setK] = useState<string>("");

  useEffect(() => {
    api.benchmark().then((b) => {
      setBench(b);
      if (b?.ks?.length) setK(String(b.ks.includes(5) ? 5 : b.ks[b.ks.length - 1]));
    }).catch((e) => setError(String((e as Error).message)));
  }, []);

  const header = (
    <div className="flex flex-wrap items-center gap-3 mb-3">
      <div className="mr-auto">
        <div className="font-semibold text-ink text-lg flex items-center gap-2"><Layers size={18} className="text-accent" /> Retrieval benchmark</div>
        <div className="text-[0.82rem] text-muted">
          Retrieval only — no LLM calls · same chunks for every strategy · ToC strategies are {STAIR_LABEL}
        </div>
      </div>
      {bench && bench.ks.length > 0 && (
        <Segmented<string> ariaLabel="Benchmark k" size="sm" value={k} onChange={setK}
          options={bench.ks.map((x) => ({ value: String(x), label: `k = ${x}` }))} />
      )}
    </div>
  );

  if (error) return <Card className="p-5">{header}<ErrorNote>Benchmark unavailable: {error}</ErrorNote></Card>;
  if (bench === undefined) return <Card className="p-5">{header}<div className="skeleton h-40 w-full" /></Card>;
  if (bench === null)
    return (
      <Card className="p-5" data-testid="bench-pending">
        {header}
        <div className="flex items-center gap-2 text-ink-2 text-[0.92rem]">
          <Hourglass size={16} className="text-warn" /> Results pending — <code className="font-mono text-[0.82rem]">runs/retrieval/benchmark.json</code> has not been generated yet.
        </div>
      </Card>
    );

  const kNum = Number(k);
  const rows = bench.strategies.filter((s) => bench.results[s.key]?.[k]);
  const metricsAt = (key: string) => bench.results[key]?.[k] ?? {};
  const best = Object.fromEntries(METRICS.map((m) => {
    const vals = rows.map((s) => metricsAt(s.key)[m.key]).filter((v): v is number => typeof v === "number");
    const uniq = new Set(vals).size > 1;
    return [m.key, !uniq ? null : m.higherBetter ? Math.max(...vals) : Math.min(...vals)];
  })) as Record<string, number | null>;

  const chartData = METRICS.filter((m) => m.chart).map((m) => ({
    metric: m.label(kNum),
    kind: m.kind,
    ...Object.fromEntries(rows.map((s) => [s.label, metricsAt(s.key)[m.key] ?? null])),
  }));

  return (
    <Card className="p-5" data-testid="bench">
      {header}
      <div className="grid xl:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)] gap-5">
        <div className="overflow-x-auto">
          <table className="w-full text-[0.88rem]">
            <thead>
              <tr className="text-[0.72rem] uppercase tracking-wider text-muted border-b border-line">
                <th className="text-left py-2 font-semibold">Strategy</th>
                {METRICS.map((m) => <th key={m.key} className="text-right py-2 pl-2 font-semibold">{m.label(kNum)}</th>)}
              </tr>
            </thead>
            <tbody>
              {rows.map((s) => {
                const r = metricsAt(s.key);
                return (
                  <tr key={s.key} className={cx("border-b border-line/60", s.key === "hybrid_toc" && "bg-surface-2")}>
                    <td className="py-2 pr-2">
                      <span className="inline-flex items-center gap-2 text-ink font-medium whitespace-nowrap">
                        <span className="w-2.5 h-2.5 rounded-sm shrink-0" style={{ background: STRATEGY_COLOR[s.key] ?? "var(--muted)" }} />
                        {s.label}
                      </span>
                      <div className="text-[0.72rem] text-muted font-mono ml-4.5">{s.key} · {s.family}</div>
                    </td>
                    {METRICS.map((m) => {
                      const v = r[m.key];
                      const isBest = best[m.key] !== null && v === best[m.key];
                      return <td key={m.key} className={cx("py-2 pl-2 text-right tabular", isBest ? "font-bold text-pass" : "text-ink")}>{fmt(m.kind, v)}</td>;
                    })}
                  </tr>
                );
              })}
            </tbody>
          </table>
          <div className="text-[0.76rem] text-muted mt-2">
            {bench.dataset.labelled_cases} labelled cases of {bench.dataset.cases} · dataset {bench.dataset.version} · chunks {bench.chunking.chunk_size}/{bench.chunking.chunk_overlap} · ToC {bench.toc_hash} · {shortDate(bench.created_at)}.
            Bold green = best; superseded retrieved: lower is better.
          </div>
        </div>
        <div className="h-[300px]">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} barGap={2} barCategoryGap="18%" margin={{ top: 8, right: 8, left: -14, bottom: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--grid)" />
              <XAxis dataKey="metric" tick={{ fill: "var(--text-2)", fontSize: 12 }} tickLine={false} axisLine={{ stroke: "var(--axis)" }} />
              <YAxis domain={[0, 1]} ticks={[0, 0.25, 0.5, 0.75, 1]} tick={{ fill: "var(--muted)", fontSize: 12 }} tickLine={false} axisLine={false} />
              <Tooltip content={<BenchTooltip />} cursor={{ fill: "var(--surface-2)" }} />
              <Legend iconType="circle" wrapperStyle={{ fontSize: 12, paddingTop: 4 }} formatter={(v) => <span style={{ color: "var(--text-2)" }}>{v}</span>} />
              {rows.map((s) => (
                <Bar key={s.key} dataKey={s.label} fill={STRATEGY_COLOR[s.key] ?? "var(--muted)"} radius={[4, 4, 0, 0]} maxBarSize={18} animationDuration={800} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </Card>
  );
}

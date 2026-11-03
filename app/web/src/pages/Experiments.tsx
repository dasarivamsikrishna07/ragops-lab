import { motion } from "motion/react";
import { ArrowDown, ArrowRight, ArrowUp, Gauge, Minus, TriangleAlert, Wrench, ExternalLink } from "lucide-react";
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api, availableKeys, CONFIG_KEYS, type Compare, type ConfigKey, type RunBrief } from "../api";
import { RetrievalBenchmark } from "../components/RetrievalBenchmark";
import { Badge, Card, Empty, ErrorNote, SeriesDot } from "../components/ui";
import { configKeyOf, cx, ms, num, pct, usd } from "../lib";
import { useStore } from "../store";
import { ProvenanceTag } from "./Evaluate";

const QUALITY: { key: string; label: string }[] = [
  { key: "pass_rate", label: "Pass rate" },
  { key: "correctness", label: "Correctness" },
  { key: "abstention_accuracy", label: "Abstention" },
  { key: "recall_at_k", label: "Recall@k" },
  { key: "precision_at_k", label: "Precision@k" },
  { key: "judge_faithfulness", label: "Judge faithful." },
];

const TABLE: { key: string; label: string; fmt: (v: number | null) => string; higherBetter: boolean | null }[] = [
  { key: "passed", label: "Cases passed / 28", fmt: (v) => num(v), higherBetter: true },
  { key: "critical_failed", label: "Policy traps failed", fmt: (v) => num(v), higherBetter: false },
  { key: "legacy_contamination_cases", label: "Used 2025 values", fmt: (v) => num(v), higherBetter: false },
  { key: "recall_at_1", label: "Recall@1", fmt: (v) => pct(v), higherBetter: true },
  { key: "mrr", label: "MRR", fmt: (v) => (v === null ? "—" : v.toFixed(2)), higherBetter: true },
  { key: "ndcg_at_k", label: "nDCG@k", fmt: (v) => (v === null ? "—" : v.toFixed(2)), higherBetter: true },
  { key: "errors", label: "Errors", fmt: (v) => num(v), higherBetter: false },
  { key: "input_tokens_per_case", label: "Input tokens / case", fmt: (v) => num(v), higherBetter: null },
  { key: "generation_cost_per_case_usd", label: "Cost / case", fmt: (v) => usd(v), higherBetter: null },
  { key: "generation_latency_p50_ms", label: "p50 latency", fmt: (v) => ms(v), higherBetter: null },
];

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: { name: string; value: number | null; color: string }[]; label?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="card px-3 py-2 text-[0.85rem]">
      <div className="font-semibold text-ink mb-1">{label}</div>
      {payload.map((p) => (
        <div key={p.name} className="flex items-center gap-2 text-ink-2">
          <span className="w-2.5 h-2.5 rounded-sm" style={{ background: p.color }} /> {p.name}
          <span className="ml-auto pl-4 font-semibold text-ink tabular">{p.value === null || p.value === undefined ? "—" : `${p.value.toFixed(0)}%`}</span>
        </div>
      ))}
    </div>
  );
}

export default function ExperimentsPage() {
  const { runs, meta } = useStore();
  const KEYS = availableKeys(meta);
  const byCfg: Record<ConfigKey, RunBrief[]> = { A: [], B: [], C: [], D: [] };
  runs.forEach((r) => byCfg[configKeyOf(r.config.name)].push(r));
  const [picked, setPicked] = useState<Partial<Record<ConfigKey, string>>>({});
  const [from, setFrom] = useState<ConfigKey>("A");
  const [to, setTo] = useState<ConfigKey>("B");
  const [cmp, setCmp] = useState<Compare | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setPicked((p) => {
      const out = { ...p };
      CONFIG_KEYS.forEach((k) => {
        if (!out[k] || !byCfg[k].some((r) => r.run_id === out[k])) {
          out[k] = (byCfg[k].find((r) => r.source === "runs") ?? byCfg[k][0])?.run_id;
        }
      });
      return out;
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [runs]);

  const sel = KEYS.map((k) => ({ k, run: byCfg[k].find((r) => r.run_id === picked[k]) })).filter((x) => x.run) as { k: ConfigKey; run: RunBrief }[];

  useEffect(() => {
    const a = picked[from], b = picked[to];
    if (!a || !b || from === to) return setCmp(null);
    api.compare(a, b).then(setCmp).catch((e) => setError(String(e.message)));
  }, [picked, from, to]);

  if (!sel.length)
    return (
      <div className="space-y-5">
        <Empty icon={<Gauge size={22} />} title="No evaluation runs yet">Run the suite in the Evaluate tab first.</Empty>
        <RetrievalBenchmark />
      </div>
    );

  const versions = new Set(sel.map((s) => s.run.dataset.version));
  const chartData = QUALITY.map((m) => ({
    metric: m.label,
    ...Object.fromEntries(sel.map((s) => {
      const v = s.run.summary[m.key] as number | null | undefined;
      return [s.run.config.label, v === null || v === undefined ? null : v * 100];
    })),
  }));

  return (
    <div className="space-y-5">
      <Card className="p-5">
        <div className="flex flex-wrap items-end gap-x-5 gap-y-3">
          <div className="mr-auto shrink-0">
            <div className="text-[0.75rem] font-semibold uppercase tracking-[0.16em] text-accent mb-1 flex items-center gap-1.5"><Gauge size={14} /> Act 3 · Change one thing, measure everything</div>
            <h1 className="text-[1.6rem] font-bold tracking-tight text-ink">Experiments · {sel.map((s) => s.k).join(" vs ")}</h1>
          </div>
          <div className="flex flex-wrap items-end gap-x-4 gap-y-3">
          {KEYS.map((k) => (
            <div key={k} className="flex flex-col gap-1 min-w-0">
              <label className="text-[0.78rem] text-muted flex items-center gap-1.5" htmlFor={`exp-${k}`}><SeriesDot k={k} /> {meta?.configs[k]?.label ?? k}</label>
              <select id={`exp-${k}`} value={picked[k] ?? ""} onChange={(e) => setPicked((p) => ({ ...p, [k]: e.target.value }))}
                className="rounded-xl bg-surface-2 border border-line px-3 py-1.5 text-[0.82rem] text-ink font-mono">
                {byCfg[k].length === 0 && <option value="">no runs</option>}
                {byCfg[k].map((r) => <option key={r.run_id} value={r.run_id} title={`${r.run_id} · ${r.provenance}`}>{r.run_id.split("-").slice(-2).join("-")} · {r.summary.passed}/{r.summary.cases}</option>)}
              </select>
            </div>
          ))}
          </div>
        </div>
        {versions.size > 1 && (
          <div className="mt-4"><ErrorNote>Selected runs use different dataset versions ({[...versions].join(", ")}) — they are NOT directly comparable.</ErrorNote></div>
        )}
      </Card>

      <div className={cx("grid gap-5", sel.length > 3 ? "2xl:grid-cols-[minmax(0,1.25fr)_minmax(0,1fr)]" : "xl:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]")}>
        <Card className="p-5">
          <div className="font-semibold text-ink">Quality metrics · same 28-case dataset</div>
          <div className="text-[0.82rem] text-muted mb-2">Percent · higher is better · hover a bar for exact values</div>
          <div className="h-[340px]">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} barGap={2} barCategoryGap="22%" margin={{ top: 22, right: 8, left: -12, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke="var(--grid)" />
                <XAxis dataKey="metric" tick={{ fill: "var(--text-2)", fontSize: 13 }} tickLine={false} axisLine={{ stroke: "var(--axis)" }} />
                <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tick={{ fill: "var(--muted)", fontSize: 12 }} tickLine={false} axisLine={false} />
                <Tooltip content={<ChartTooltip />} cursor={{ fill: "var(--surface-2)" }} />
                <Legend iconType="circle" wrapperStyle={{ fontSize: 13, paddingTop: 6 }} formatter={(v) => <span style={{ color: "var(--text-2)" }}>{v}</span>} />
                {sel.map((s) => (
                  <Bar key={s.k} dataKey={s.run.config.label} fill={`var(--series-${s.k.toLowerCase()})`} radius={[4, 4, 0, 0]} maxBarSize={26} animationDuration={900}>
                    {(s.k === "B" || s.k === "D") && <LabelList dataKey={s.run.config.label} position="top" formatter={(v) => (v === null || v === undefined ? "" : `${Math.round(Number(v))}`)} style={{ fill: "var(--text-2)", fontSize: 11, fontWeight: 600 }} />}
                  </Bar>
                ))}
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="p-5">
          <div className="font-semibold text-ink mb-3">Safety, cost and speed</div>
          <div className="overflow-x-auto">
          <table className="w-full text-[0.9rem]">
            <thead>
              <tr className="text-[0.75rem] uppercase tracking-wider text-muted border-b border-line">
                <th className="text-left py-2 font-semibold">Metric</th>
                {sel.map((s) => <th key={s.k} className="text-right py-2 font-semibold"><span className="inline-flex items-center gap-1.5"><SeriesDot k={s.k} size={8} />{s.k}</span></th>)}
              </tr>
            </thead>
            <tbody>
              {TABLE.map((m) => {
                const vals = sel.map((s) => s.run.summary[m.key] as number | null);
                const known = vals.filter((v): v is number => v !== null && v !== undefined);
                const best = m.higherBetter === null || !known.length ? null : m.higherBetter ? Math.max(...known) : Math.min(...known);
                return (
                  <tr key={m.key} className="border-b border-line/60">
                    <td className="py-2 pr-2 text-ink-2 whitespace-nowrap">{m.label}</td>
                    {vals.map((v, i) => (
                      <td key={i} className={cx("py-2 text-right tabular", best !== null && v === best && known.length > 1 && new Set(known).size > 1 ? "font-bold text-pass" : "text-ink")}>
                        {m.fmt(v ?? null)}
                      </td>
                    ))}
                  </tr>
                );
              })}
              <tr className="border-b border-line/60">
                <td className="py-2 text-ink-2">Provenance</td>
                {sel.map((s) => <td key={s.k} className="py-2 text-right"><ProvenanceTag p={s.run.provenance} /></td>)}
              </tr>
            </tbody>
          </table>
          </div>
          <div className="text-[0.78rem] text-muted mt-3">Cost and latency are provider-reported usage of the original API calls. Bold green = best where lower/higher is clearly better.</div>
        </Card>
      </div>

      <Card className="p-5">
        <div className="flex flex-wrap items-center gap-3 mb-4">
          <div className="font-semibold text-ink text-lg">What changed?</div>
          <select aria-label="Compare from" value={from} onChange={(e) => setFrom(e.target.value as ConfigKey)} className="rounded-xl bg-surface-2 border border-line px-3 py-1.5 text-[0.9rem] text-ink">
            {sel.map((s) => <option key={s.k} value={s.k}>{s.run.config.label}</option>)}
          </select>
          <ArrowRight size={18} className="text-muted" />
          <select aria-label="Compare to" value={to} onChange={(e) => setTo(e.target.value as ConfigKey)} className="rounded-xl bg-surface-2 border border-line px-3 py-1.5 text-[0.9rem] text-ink">
            {sel.map((s) => <option key={s.k} value={s.k}>{s.run.config.label}</option>)}
          </select>
          {cmp && !cmp.same_dataset && <Badge tone="fail" icon={<TriangleAlert size={12} />}>different datasets</Badge>}
        </div>
        {error && <ErrorNote>{error}</ErrorNote>}
        {from === to && <div className="text-muted">Pick two different configurations.</div>}
        {cmp && from !== to && (
          <div className="grid lg:grid-cols-3 gap-5">
            <div>
              <div className="text-[0.75rem] font-semibold uppercase tracking-wider text-muted mb-2 flex items-center gap-1.5"><Wrench size={13} /> Configuration diff</div>
              <div className="space-y-1.5">
                {cmp.config_diff.length === 0 && <div className="text-muted text-[0.9rem]">Identical settings.</div>}
                {cmp.config_diff.map((d) => (
                  <div key={d.key} className="rounded-lg bg-surface-2 px-3 py-2 text-[0.88rem] flex items-center gap-2">
                    <span className="text-ink-2 w-36 shrink-0">{d.key.replace(/_/g, " ")}</span>
                    <span className="font-mono text-ink truncate">{String(d.a)}</span>
                    <ArrowRight size={14} className="text-muted shrink-0" />
                    <span className="font-mono text-ink font-semibold truncate">{String(d.b)}</span>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <div className="text-[0.75rem] font-semibold uppercase tracking-wider text-muted mb-2">Metric deltas</div>
              <div className="space-y-1">
                {cmp.metrics.filter((m) => m.delta !== null).map((m) => (
                  <div key={m.metric} className="flex items-center gap-2 text-[0.88rem]">
                    <span className="text-ink-2 flex-1">{m.metric.replace(/_/g, " ")}</span>
                    <span className="tabular text-muted">{fmtMetric(m.metric, m.a)}</span>
                    <ArrowRight size={12} className="text-muted" />
                    <span className="tabular text-ink font-semibold">{fmtMetric(m.metric, m.b)}</span>
                    <span className={cx("w-6 grid place-items-center", m.verdict === "better" ? "text-pass" : m.verdict === "worse" ? "text-fail" : "text-muted")} title={m.verdict}>
                      {m.verdict === "better" ? <ArrowUp size={15} /> : m.verdict === "worse" ? <ArrowDown size={15} /> : <Minus size={15} />}
                    </span>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <div className="text-[0.75rem] font-semibold uppercase tracking-wider text-muted mb-2">Cases that flipped ({cmp.case_flips.length})</div>
              <div className="grid grid-cols-2 gap-2">
                {cmp.case_flips.length === 0 && <div className="text-muted text-[0.9rem] col-span-2">No case changed outcome.</div>}
                {cmp.case_flips.map((f, i) => (
                  <motion.div key={f.case_id} initial={{ rotateX: 90, opacity: 0 }} animate={{ rotateX: 0, opacity: 1 }} transition={{ delay: i * 0.05 }}
                    className={cx("rounded-lg border px-3 py-2", f.change === "fixed" ? "border-pass/40 bg-pass-soft" : "border-fail/40 bg-fail-soft")}
                    title={f.change === "fixed" ? `Before: ${f.reason_before ?? ""}` : `Now: ${f.reason_now ?? ""}`}>
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold text-ink">{f.case_id}</span>
                      <span className={cx("text-[0.72rem] font-bold uppercase", f.change === "fixed" ? "text-pass" : "text-fail")}>{f.change}</span>
                    </div>
                    <div className="text-[0.75rem] text-muted truncate">{f.case_type.replace(/_/g, " ")}</div>
                  </motion.div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Card>

      <RetrievalBenchmark />

      {meta && (
        <Card className="p-4 flex flex-wrap items-center gap-3 text-[0.88rem]">
          <ExternalLink size={16} className="text-accent" />
          <span className="text-ink-2">Every run is also logged to <b className="text-ink">MLflow</b>. Start the UI with</span>
          <code className="font-mono text-[0.8rem] bg-surface-2 border border-line rounded-lg px-2 py-1 text-ink">mlflow ui --backend-store-uri "{meta.mlflow_uri}"</code>
          <a href="http://127.0.0.1:5000" target="_blank" rel="noreferrer" className="text-accent hover:underline">open http://127.0.0.1:5000</a>
        </Card>
      )}
    </div>
  );
}

const COUNT_METRICS = new Set(["passed", "errors", "critical_failed", "legacy_contamination_cases", "input_tokens_per_case"]);

function fmtMetric(metric: string, v: number | null): string {
  if (v === null || v === undefined) return "—";
  if (metric.includes("cost")) return usd(v);
  if (metric.includes("latency")) return ms(v);
  if (metric === "mrr" || metric === "ndcg_at_k") return v.toFixed(2);
  if (COUNT_METRICS.has(metric)) return num(v, 1).replace(/\.0$/, "");
  return pct(v);
}

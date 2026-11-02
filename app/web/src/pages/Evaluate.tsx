import { motion } from "motion/react";
import { CheckCircle2, ChevronRight, CircleAlert, Database, FlaskConical, Play, Radio, XCircle } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, CONFIG_KEYS, type ConfigKey, type Job, type Run, type RunBrief } from "../api";
import { Badge, Button, Card, CountUp, Empty, ErrorNote, Modal, Segmented, SeriesDot, Stat, Toggle } from "../components/ui";
import { caseStatus, caseTypeLabel, configKeyOf, cx, ms, pct, shortDate, usd } from "../lib";
import { useStore } from "../store";

export function ProvenanceTag({ p }: { p: RunBrief["provenance"] }) {
  if (p === "live") return <Badge tone="pass" icon={<Radio size={12} />}>live run</Badge>;
  if (p === "cache") return <Badge tone="info" icon={<Database size={12} />}>replayed real responses</Badge>;
  if (p === "mixed") return <Badge tone="info" icon={<Database size={12} />}>live + replayed</Badge>;
  return <Badge tone="fail">no responses</Badge>;
}

function HBars({ rows }: { rows: { label: string; value: number; text: string; tone?: string }[] }) {
  return (
    <div className="space-y-3">
      {rows.map((r, i) => (
        <div key={r.label} className="grid grid-cols-[140px_1fr_64px] items-center gap-3" title={`${r.label}: ${r.text}`}>
          <div className="text-[0.9rem] text-ink-2 truncate">{r.label}</div>
          <div className="h-[22px] rounded-md bg-surface-2 overflow-hidden">
            <motion.div
              className="h-full rounded-r-[4px]"
              style={{ background: r.tone ?? "var(--accent)" }}
              initial={{ width: 0 }}
              animate={{ width: `${Math.max(r.value * 100, r.value > 0 ? 2 : 0)}%` }}
              transition={{ delay: 0.1 + i * 0.07, duration: 0.7, ease: [0.16, 1, 0.3, 1] }}
            />
          </div>
          <div className="text-[0.92rem] font-semibold text-ink tabular text-right">{r.text}</div>
        </div>
      ))}
    </div>
  );
}

function ProgressPanel({ job }: { job: Job }) {
  const { meta } = useStore();
  const total = job.total || meta?.dataset.cases || 28;
  const frac = job.done / total;
  const R = 46;
  const C = 2 * Math.PI * R;
  const results = [...job.last].reverse();
  return (
    <Card className="p-6 flex items-center gap-8">
      <svg width="120" height="120" viewBox="0 0 120 120" className="shrink-0" role="img" aria-label={`${job.done} of ${total} cases evaluated`}>
        <circle cx="60" cy="60" r={R} stroke="var(--surface-3)" strokeWidth="10" fill="none" />
        <motion.circle
          cx="60" cy="60" r={R} stroke="var(--accent)" strokeWidth="10" fill="none" strokeLinecap="round"
          strokeDasharray={C} animate={{ strokeDashoffset: C * (1 - frac) }} transform="rotate(-90 60 60)"
        />
        <text x="60" y="58" textAnchor="middle" className="fill-[var(--text)] font-bold" fontSize="22">{job.done}</text>
        <text x="60" y="78" textAnchor="middle" className="fill-[var(--muted)]" fontSize="12">of {total}</text>
      </svg>
      <div className="flex-1">
        <div className="text-lg font-semibold text-ink">Running the 28-case evaluation suite · configuration {job.config} · {job.mode} mode</div>
        <div className="text-[0.9rem] text-muted mb-3">Every case: retrieve → generate → score against its labels{job.mode !== "cached" ? " (live calls use the free-tier quota)" : ""}.</div>
        <div className="flex flex-wrap gap-1.5">
          {Array.from({ length: total }).map((_, i) => {
            const r = results[i];
            return (
              <motion.div
                key={i}
                initial={false}
                animate={{ scale: r ? [1.3, 1] : 1 }}
                className={cx("w-9 h-9 rounded-lg grid place-items-center text-[0.65rem] font-mono font-semibold border",
                  !r ? "border-line bg-surface-2 text-muted" : r.errored ? "border-warn/50 bg-warn-soft text-warn" : r.passed ? "border-pass/50 bg-pass-soft text-pass" : "border-fail/50 bg-fail-soft text-fail")}
                title={r ? `${r.case_id}: ${r.errored ? "error" : r.passed ? "pass" : "fail"}` : "pending"}
              >
                {r?.case_id ?? ""}
              </motion.div>
            );
          })}
        </div>
      </div>
    </Card>
  );
}

export function RunView({ run }: { run: Run }) {
  const { openCase } = useStore();
  const s = run.summary;
  const [onlyFail, setOnlyFail] = useState<"fail" | "all">("fail");
  const [type, setType] = useState<string | null>(null);
  const types = Object.keys(run.per_category);
  const layers = useMemo(() => {
    const out: Record<string, number> = {};
    run.cases.filter((c) => !c.passed).forEach((c) => {
      const l = c.errored ? "error" : c.failure_layer || "other";
      out[l] = (out[l] ?? 0) + 1;
    });
    return Object.entries(out).sort((a, b) => b[1] - a[1]);
  }, [run]);
  const failed = run.cases.filter((c) => !c.passed).length;
  const rows = run.cases.filter((c) => (onlyFail === "all" || !c.passed) && (!type || c.case_type === type));
  const k = configKeyOf(run.config.name);

  return (
    <div className="space-y-5">
      <Card className="p-5 flex flex-wrap items-center gap-x-5 gap-y-2">
        <div className="flex items-center gap-2 text-lg font-semibold text-ink"><SeriesDot k={k} size={12} /> {run.config.label}</div>
        <span className="font-mono text-[0.85rem] text-muted">{run.run_id}</span>
        <ProvenanceTag p={run.provenance} />
        <span className="text-[0.85rem] text-muted">{shortDate(run.created_at)} · dataset {run.dataset.version} · judge {run.judge_enabled ? run.models.judge.model : "off"}</span>
        <span className="text-[0.85rem] text-ink-2 basis-full">{run.provenance_note}</span>
        {run.setup_error && <div className="basis-full"><ErrorNote>Setup error: {run.setup_error}</ErrorNote></div>}
      </Card>

      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        <Stat big label="Cases passed" value={<><CountUp value={s.passed} format={(v) => Math.round(v).toString()} /><span className="text-muted text-[1.3rem]">/{s.cases}</span></>}
          tone={s.passed === s.cases ? "pass" : undefined} sub={`${pct(s.pass_rate)} pass rate`} />
        <Stat big label="Correctness" value={<CountUp value={(s.correctness ?? 0) * 100} format={(v) => `${Math.round(v)}%`} />} sub="answer has every required fact" />
        <Stat big label="Abstention accuracy" value={<CountUp value={(s.abstention_accuracy ?? 0) * 100} format={(v) => `${Math.round(v)}%`} />} sub="answered vs declined correctly" />
        <Stat big label="Outdated-policy traps failed" value={<>{s.critical_failed}<span className="text-muted text-[1.3rem]">/{s.critical_cases}</span></>}
          tone={s.critical_failed > 0 ? "fail" : "pass"} sub="must be 0 to release" />
        <Stat big label="Recall@k" value={<CountUp value={(s.recall_at_k ?? 0) * 100} format={(v) => `${Math.round(v)}%`} />} sub="needed sections retrieved" />
        <Stat big label="MRR" value={s.mrr === null ? "—" : <CountUp value={s.mrr} format={(v) => v.toFixed(2)} />} sub="rank of first relevant hit" />
      </div>
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        <Stat label="Precision@k" value={pct(s.precision_at_k)} />
        <Stat label="Judge faithfulness" value={pct(s.judge_faithfulness)} sub="LLM judge · informational" />
        <Stat label="Judge relevance" value={pct(s.judge_relevance)} sub="LLM judge · informational" />
        <Stat label="Errors" value={`${s.errors} (${pct(s.error_rate)})`} tone={s.errors > 0 ? "warn" : undefined} />
        <Stat label="p50 generation latency" value={ms(s.generation_latency_p50_ms)} />
        <Stat label="Generation cost / case" value={usd(s.generation_cost_per_case_usd)} />
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <Card className="p-5">
          <div className="font-semibold text-ink mb-0.5">Pass rate by case type</div>
          <div className="text-[0.82rem] text-muted mb-4">Same 28 labelled cases for every configuration</div>
          <HBars
            rows={types.map((t) => {
              const c = run.per_category[t];
              return { label: caseTypeLabel(t), value: c.pass_rate, text: `${c.passed}/${c.cases}`, tone: c.pass_rate < 0.6 ? "var(--fail)" : undefined };
            })}
          />
        </Card>
        <Card className="p-5">
          <div className="font-semibold text-ink mb-0.5">Where the {failed} failure{failed === 1 ? "" : "s"} happened</div>
          <div className="text-[0.82rem] text-muted mb-4">Failure layer assigned by the deterministic scorer</div>
          {layers.length === 0 ? (
            <div className="text-pass font-medium flex items-center gap-2"><CheckCircle2 size={18} /> No failures.</div>
          ) : (
            <HBars rows={layers.map(([l, n]) => ({ label: l, value: n / Math.max(failed, 1), text: String(n), tone: "var(--fail)" }))} />
          )}
        </Card>
      </div>

      <Card className="p-5">
        <div className="flex flex-wrap items-center gap-3 mb-4">
          <div className="font-semibold text-ink mr-2">Cases</div>
          <Segmented<"fail" | "all">
            ariaLabel="Case filter"
            size="sm"
            value={onlyFail}
            onChange={setOnlyFail}
            options={[{ value: "fail", label: `Failed (${failed})` }, { value: "all", label: `All (${run.cases.length})` }]}
          />
          <div className="flex flex-wrap gap-1.5">
            {types.map((t) => (
              <button key={t} onClick={() => setType(type === t ? null : t)}
                className={cx("rounded-full border px-3 py-1 text-[0.8rem] cursor-pointer", type === t ? "border-accent bg-accent-soft text-ink" : "border-line text-ink-2 hover:text-ink")}>
                {caseTypeLabel(t)}
              </button>
            ))}
          </div>
          <span className="ml-auto text-[0.82rem] text-muted">Click a case to inspect its evidence</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-[0.9rem]">
            <thead>
              <tr className="text-left text-[0.75rem] uppercase tracking-wider text-muted border-b border-line">
                <th className="py-2 pr-3 font-semibold">Result</th>
                <th className="py-2 pr-3 font-semibold">Case</th>
                <th className="py-2 pr-3 font-semibold">Question</th>
                <th className="py-2 pr-3 font-semibold">Expected → got</th>
                <th className="py-2 pr-3 font-semibold">Why</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((c) => {
                const st = caseStatus(c);
                return (
                  <tr key={c.case_id} onClick={() => openCase(run, c.case_id)} className="border-b border-line/60 hover:bg-surface-2 cursor-pointer group">
                    <td className="py-2.5 pr-3">
                      <span className={cx("inline-flex items-center gap-1 font-semibold text-[0.8rem]", st === "PASS" ? "text-pass" : st === "FAIL" ? "text-fail" : "text-warn")}>
                        {st === "PASS" ? <CheckCircle2 size={16} /> : st === "FAIL" ? <XCircle size={16} /> : <CircleAlert size={16} />} {st}
                      </span>
                    </td>
                    <td className="py-2.5 pr-3 whitespace-nowrap">
                      <span className="font-mono font-semibold text-ink">{c.case_id}</span>
                      <span className="text-muted text-[0.78rem] ml-2">{caseTypeLabel(c.case_type)}</span>
                    </td>
                    <td className="py-2.5 pr-3 text-ink max-w-[420px] truncate" title={c.question}>{c.question}</td>
                    <td className="py-2.5 pr-3 whitespace-nowrap text-ink-2">
                      {c.expected_answerable ? "answer" : "abstain"} → {c.predicted_answerable === null ? "—" : c.predicted_answerable ? "answered" : "abstained"}
                    </td>
                    <td className="py-2.5 pr-3 text-ink-2 max-w-[420px] truncate" title={c.failure_reason ?? ""}>{c.failure_reason ?? ""}</td>
                    <td className="py-2.5 text-muted group-hover:text-ink"><ChevronRight size={16} /></td>
                  </tr>
                );
              })}
              {rows.length === 0 && (
                <tr><td colSpan={6} className="py-6 text-center text-muted">No cases match this filter.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

export default function EvaluatePage() {
  const { runs, mode, refreshRuns, refreshQuota } = useStore();
  const [cfg, setCfg] = useState<ConfigKey>("A");
  const [runId, setRunId] = useState<string | null>(null);
  const [run, setRun] = useState<Run | null>(null);
  const [judge, setJudge] = useState(true);
  const [job, setJob] = useState<Job | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const poll = useRef<number | null>(null);

  const forCfg = runs.filter((r) => configKeyOf(r.config.name) === cfg);

  // Default to the newest saved run of the chosen configuration.
  useEffect(() => {
    if (job?.status === "running") return;
    const first = forCfg.find((r) => r.source === "runs") ?? forCfg[0];
    setRunId(first?.run_id ?? null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cfg, runs.length]);

  useEffect(() => {
    if (!runId) return setRun(null);
    let alive = true;
    api.run(runId).then((r) => alive && setRun(r)).catch((e) => alive && setError(String(e.message)));
    return () => {
      alive = false;
    };
  }, [runId]);

  useEffect(() => () => {
    if (poll.current) window.clearInterval(poll.current);
  }, []);

  const start = async () => {
    setConfirm(false);
    setError(null);
    try {
      const j = await api.evaluate(cfg, judge, mode);
      setJob(j);
      poll.current = window.setInterval(async () => {
        const cur = await api.job(j.id);
        setJob(cur);
        if (cur.status !== "running") {
          if (poll.current) window.clearInterval(poll.current);
          poll.current = null;
          await refreshRuns();
          refreshQuota();
          if (cur.run_id) setRunId(cur.run_id);
          if (cur.error) setError(cur.error);
        }
      }, 600);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const running = job?.status === "running";

  return (
    <div className="space-y-5">
      <Card className="p-5">
        <div className="flex flex-wrap items-center gap-5">
          <div>
            <div className="text-[0.75rem] font-semibold uppercase tracking-[0.16em] text-accent mb-1 flex items-center gap-1.5"><FlaskConical size={14} /> Act 2 · Measure, don't guess</div>
            <h1 className="text-[1.6rem] font-bold tracking-tight text-ink">Evaluation suite</h1>
          </div>
          <Segmented<ConfigKey>
            ariaLabel="Configuration to evaluate"
            value={cfg}
            onChange={setCfg}
            options={CONFIG_KEYS.map((k) => ({ value: k, label: <><SeriesDot k={k} /> {k} · {({ A: "Baseline", B: "Improved", C: "Cost-cut" } as const)[k]}</> }))}
          />
          <div className="flex items-center gap-2">
            <label className="text-[0.85rem] text-muted" htmlFor="run-pick">Saved run</label>
            <select
              id="run-pick"
              value={runId ?? ""}
              onChange={(e) => setRunId(e.target.value || null)}
              className="rounded-xl bg-surface-2 border border-line px-3 py-2 text-[0.85rem] text-ink font-mono"
            >
              {forCfg.length === 0 && <option value="">no runs yet</option>}
              {forCfg.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  {r.run_id} · {r.provenance} · {r.summary.passed}/{r.summary.cases}{r.source === "demo" ? " (quota hit)" : ""}
                </option>
              ))}
            </select>
          </div>
          <div className="ml-auto flex items-center gap-4">
            <Toggle checked={judge} onChange={setJudge} label="LLM judge" />
            <Button icon={<Play size={17} />} disabled={running} onClick={() => (mode === "cached" ? start() : setConfirm(true))}>
              {running ? "Running…" : `Run suite (${mode})`}
            </Button>
          </div>
        </div>
      </Card>

      <Modal
        open={confirm}
        onClose={() => setConfirm(false)}
        title={`Run the suite in ${mode.toUpperCase()} mode?`}
        actions={<><Button variant="ghost" onClick={() => setConfirm(false)}>Cancel</Button><Button onClick={start}>Run it</Button></>}
      >
        This can make up to <b>{28 + (judge ? 28 : 0)}</b> Gemini calls (28 answers{judge ? " + up to 28 judge calls" : ""}) from today's free-tier quota.
        {mode === "auto" && " Cases with a recorded response replay it instead."} A new run file is saved in <code className="font-mono">runs/</code>.
      </Modal>

      {error && <ErrorNote>{error}</ErrorNote>}
      {running && job && <ProgressPanel job={job} />}
      {!running && (run ? <RunView run={run} /> : <Empty icon={<FlaskConical size={22} />} title="No run selected">Run the suite, or pick a saved run.</Empty>)}
    </div>
  );
}

import { AnimatePresence, motion } from "motion/react";
import { BadgeCheck, CheckCircle2, CircleDashed, CircleHelp, Copy, ShieldAlert, ShieldCheck, ShieldQuestion, Star, TerminalSquare, XCircle } from "lucide-react";
import { useState } from "react";
import { api, type GateResult, type GateRule, type RunBrief } from "../api";
import { Badge, Button, Card, Empty, ErrorNote, Modal, SeriesDot } from "../components/ui";
import { configKeyOf, cx, pct, shortDate } from "../lib";
import { useStore } from "../store";
import { ProvenanceTag } from "./Evaluate";

const DECISION = {
  PASS: { tone: "pass", icon: <ShieldCheck size={56} />, line: "Safe to release — every rule holds against the approved reference." },
  FAIL: { tone: "fail", icon: <ShieldAlert size={56} />, line: "Release blocked — this candidate would ship known regressions." },
  INCONCLUSIVE: { tone: "warn", icon: <ShieldQuestion size={56} />, line: "Not enough valid evidence to decide — fix the run and re-evaluate." },
} as const;

function Meter({ value, threshold, minimum }: { value: number; threshold: number; minimum: boolean }) {
  const ok = minimum ? value >= threshold : value <= threshold;
  return (
    <div className="mt-3">
      <div className="relative h-3 rounded-full bg-surface-3 overflow-visible">
        <motion.div className="h-full rounded-full" style={{ background: ok ? "var(--pass)" : "var(--fail)" }}
          initial={{ width: 0 }} animate={{ width: `${Math.min(value, 1) * 100}%` }} transition={{ duration: 0.8, delay: 0.3 }} />
        <div className="absolute -top-1.5 -bottom-1.5 w-0.5 bg-ink" style={{ left: `${threshold * 100}%` }} title={`threshold ${pct(threshold)}`} />
      </div>
      <div className="flex justify-between text-[0.78rem] mt-1.5 tabular">
        <span className={cx("font-semibold", ok ? "text-pass" : "text-fail")}>observed {pct(value, 1)}</span>
        <span className="text-muted">{minimum ? "minimum" : "maximum"} {pct(threshold)}</span>
      </div>
    </div>
  );
}

function DropBars({ o, limit, ok }: { o: { reference: number; candidate: number; drop_pp: number }; limit: string; ok: boolean }) {
  return (
    <div className="mt-3 space-y-1.5">
      {[{ l: "reference", v: o.reference, c: "var(--muted)" }, { l: "candidate", v: o.candidate, c: ok ? "var(--pass)" : "var(--fail)" }].map((r, i) => (
        <div key={r.l} className="grid grid-cols-[76px_1fr_48px] items-center gap-2 text-[0.8rem]">
          <span className="text-muted">{r.l}</span>
          <div className="h-2.5 rounded-full bg-surface-3 overflow-hidden">
            <motion.div className="h-full rounded-full" style={{ background: r.c }} initial={{ width: 0 }} animate={{ width: `${r.v * 100}%` }} transition={{ duration: 0.7, delay: 0.3 + i * 0.1 }} />
          </div>
          <span className="text-ink font-semibold tabular text-right">{pct(r.v)}</span>
        </div>
      ))}
      <div className="text-[0.8rem] text-ink-2 tabular">
        change <b className={o.drop_pp > 0 ? "text-fail" : "text-pass"}>{o.drop_pp > 0 ? "−" : "+"}{Math.abs(o.drop_pp).toFixed(1)} pp</b> · allowed drop {limit.replace("≤", "≤ ")}
      </div>
    </div>
  );
}

function RuleCard({ r, index, onCase }: { r: GateRule; index: number; onCase: (id: string) => void }) {
  const st = r.status;
  const icon = st === "PASS" ? <CheckCircle2 size={22} /> : st === "FAIL" ? <XCircle size={22} /> : <CircleDashed size={22} />;
  const o = r.observed as unknown;
  return (
    <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.5 + index * 0.08 }}>
      <Card className={cx("p-5 h-full flex flex-col", st === "FAIL" && "border-fail/50")}>
        <div className="flex items-start gap-3">
          <span className={cx(st === "PASS" ? "text-pass" : st === "FAIL" ? "text-fail" : "text-muted")}>{icon}</span>
          <div className="flex-1">
            <div className="font-semibold text-ink leading-snug">{r.title}</div>
            <div className={cx("text-[0.75rem] font-bold uppercase tracking-wider mt-0.5", st === "PASS" ? "text-pass" : st === "FAIL" ? "text-fail" : "text-muted")}>
              {st === "not_evaluated" ? "not evaluated" : st}
            </div>
          </div>
        </div>
        {typeof o === "number" && typeof r.threshold === "number" && (
          <Meter value={o} threshold={r.threshold} minimum={r.id === "abstention"} />
        )}
        {o !== null && typeof o === "object" && "drop_pp" in (o as object) && (
          <DropBars o={o as { reference: number; candidate: number; drop_pp: number }} limit={String(r.threshold)} ok={st === "PASS"} />
        )}
        {typeof o === "string" && <div className="mt-3 text-[1.4rem] font-bold tabular text-ink">{o}</div>}
        <div className="text-[0.88rem] text-ink-2 mt-3 leading-relaxed">{r.explanation}</div>
        {r.cases.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-3">
            {r.cases.map((c) => (
              <button key={c} onClick={() => onCase(c)} className="font-mono text-[0.78rem] rounded-md border border-line bg-surface-2 px-1.5 py-0.5 text-ink hover:border-accent cursor-pointer" title="Inspect this case">
                {c}
              </button>
            ))}
          </div>
        )}
        {st === "FAIL" && r.production_consequence && (
          <div className="mt-auto pt-3">
            <div className="rounded-lg bg-fail-soft border border-fail/30 px-3 py-2 text-[0.84rem] text-fail">
              <b>Production risk:</b> {r.production_consequence}
            </div>
          </div>
        )}
      </Card>
    </motion.div>
  );
}

function CandidateCard({ r, active, onClick }: { r: RunBrief; active: boolean; onClick: () => void }) {
  const k = configKeyOf(r.config.name);
  return (
    <button onClick={onClick} aria-pressed={active}
      className={cx("w-full text-left rounded-xl border px-4 py-3 transition-all cursor-pointer", active ? "border-accent bg-accent-soft" : "border-line bg-surface-2 hover:border-line-strong")}>
      <div className="flex items-center gap-2">
        <SeriesDot k={k} />
        <span className="font-semibold text-ink">{r.config.label}</span>
        {r.is_reference && <Badge tone="accent" icon={<Star size={11} />}>reference</Badge>}
        {r.source === "demo" && (r.summary.errors > 0 ? <Badge tone="warn">quota hit</Badge> : <Badge tone="neutral">demo run</Badge>)}
        <span className="ml-auto text-[0.85rem] font-semibold text-ink tabular">{r.summary.passed}/{r.summary.cases}</span>
      </div>
      <div className="flex items-center gap-2 mt-1">
        <span className="font-mono text-[0.75rem] text-muted truncate">{r.run_id}</span>
        <span className="ml-auto"><ProvenanceTag p={r.provenance} /></span>
      </div>
    </button>
  );
}

export default function GatePage() {
  const { runs, meta, refreshMeta, refreshRuns, openCase } = useStore();
  const [cand, setCand] = useState<string | null>(null);
  const [gate, setGate] = useState<GateResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [approveOpen, setApproveOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  const candidate = cand ?? runs.find((r) => r.config.name.startsWith("C") && r.source === "runs")?.run_id ?? runs[0]?.run_id ?? null;
  // Never show a verdict that belongs to a different candidate.
  const shown = gate && gate.candidate_run_id === candidate ? gate : null;
  const ref = meta?.reference;
  const rules = meta?.gate_rules;

  const runGate = async () => {
    if (!candidate) return;
    setBusy(true);
    setError(null);
    try {
      setGate(await api.gate(candidate));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const approve = async () => {
    setApproveOpen(false);
    if (!candidate) return;
    try {
      await api.approve(candidate);
      await Promise.all([refreshMeta(), refreshRuns()]);
      setGate(null);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const openGateCase = async (caseId: string) => {
    if (!candidate) return;
    const run = await api.run(candidate);
    openCase(run, caseId);
  };

  if (!runs.length) return <Empty icon={<ShieldCheck size={22} />} title="No runs to gate yet">Run an evaluation first.</Empty>;

  return (
    <div className="space-y-5">
      <div className="grid xl:grid-cols-[400px_1fr] gap-5">
        <div className="space-y-5">
          <Card className="p-5">
            <div className="text-[0.75rem] font-semibold uppercase tracking-[0.16em] text-accent mb-1 flex items-center gap-1.5"><ShieldCheck size={14} /> Act 4 · Automate the "no"</div>
            <h1 className="text-[1.6rem] font-bold tracking-tight text-ink mb-3">Release gate</h1>
            <div className="text-[0.78rem] font-semibold uppercase tracking-wider text-muted mb-2">Candidate run</div>
            <div className="space-y-2">
              {runs.map((r) => (
                <CandidateCard key={r.run_id} r={r} active={r.run_id === candidate} onClick={() => setCand(r.run_id)} />
              ))}
            </div>
            <div className="flex gap-2 mt-4">
              <Button className="flex-1" icon={<ShieldCheck size={18} />} onClick={runGate} disabled={busy || !candidate}>
                {busy ? "Checking…" : "Run release gate"}
              </Button>
              <Button variant="ghost" icon={<BadgeCheck size={17} />} onClick={() => setApproveOpen(true)} title="Make this run the approved reference">Approve</Button>
            </div>
          </Card>

          <Card className="p-5">
            <div className="font-semibold text-ink mb-1">Approved reference</div>
            {ref ? (
              <div className="text-[0.88rem] text-ink-2 space-y-1">
                <div className="flex items-center gap-2"><SeriesDot k={configKeyOf(ref.config.name)} /> <b className="text-ink">{ref.config.label}</b> <ProvenanceTag p={ref.provenance} /></div>
                <div className="font-mono text-[0.78rem] text-muted">{ref.run_id}</div>
                <div className="text-[0.8rem] text-muted">approved {shortDate(ref.approval?.approved_at)} · dataset {ref.dataset.version}</div>
              </div>
            ) : (
              <div className="text-warn text-[0.9rem]">No approved reference yet — approve a real run of B.</div>
            )}
            {rules && (
              <>
                <div className="font-semibold text-ink mt-4 mb-1.5">Rules · configs/gate.yaml</div>
                <ul className="text-[0.86rem] text-ink-2 space-y-1">
                  <li>• FAIL if abstention accuracy &lt; <b className="text-ink">{pct(Number(rules.min_abstention_accuracy))}</b></li>
                  <li>• FAIL if <b className="text-ink">any</b> outdated-policy trap fails</li>
                  <li>• FAIL if correctness drops &gt; <b className="text-ink">{String(rules.max_correctness_drop_pp)} pp</b></li>
                  <li>• FAIL if Recall@k drops &gt; <b className="text-ink">{String(rules.max_recall_drop_pp)} pp</b></li>
                  <li>• FAIL if error rate &gt; <b className="text-ink">{pct(Number(rules.max_error_rate))}</b></li>
                  <li className="flex gap-1"><CircleHelp size={14} className="mt-0.5 shrink-0 text-warn" /> INCONCLUSIVE if datasets differ, evidence is missing, or &gt; {pct(Number(rules.inconclusive_error_rate))} of calls failed</li>
                </ul>
              </>
            )}
          </Card>
        </div>

        <div className="space-y-5 min-w-0">
          {error && <ErrorNote>{error}</ErrorNote>}
          <AnimatePresence mode="wait">
            {shown ? (
              <motion.div key={shown.candidate_run_id + shown.decision} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                <motion.div
                  initial={{ scale: 1.6, opacity: 0, rotate: -4 }}
                  animate={{ scale: 1, opacity: 1, rotate: 0 }}
                  transition={{ type: "spring", stiffness: 300, damping: 16 }}
                  className={cx(
                    "rounded-3xl border-2 p-7 flex items-center gap-6",
                    shown.decision === "PASS" ? "border-pass bg-pass-soft text-pass" : shown.decision === "FAIL" ? "border-fail bg-fail-soft text-fail" : "border-warn bg-warn-soft text-warn",
                  )}
                  style={{ boxShadow: `0 0 60px -12px var(--${shown.decision === "PASS" ? "pass" : shown.decision === "FAIL" ? "fail" : "warn"})` }}
                >
                  {DECISION[shown.decision].icon}
                  <div className="flex-1">
                    <div className="text-[0.85rem] font-bold uppercase tracking-[0.2em] opacity-80">Release gate</div>
                    <div className="text-[3.2rem] font-black tracking-tight leading-none">{shown.decision}</div>
                    <div className="text-ink mt-2 text-[1.02rem]">{DECISION[shown.decision].line}</div>
                  </div>
                  <div className="text-right text-[0.85rem]">
                    <div className="text-muted">exit code</div>
                    <div className="text-[2.2rem] font-black tabular leading-none">{shown.exit_code}</div>
                    <div className="text-muted mt-1">{shown.failed_rules.length} rule{shown.failed_rules.length === 1 ? "" : "s"} failed</div>
                  </div>
                </motion.div>

                <div className="text-[0.85rem] text-muted mt-3 flex flex-wrap gap-x-2">
                  <span>reference <b className="text-ink-2">{shown.reference_config}</b> <span className="font-mono">{shown.reference_run_id}</span></span>
                  <span>vs candidate <b className="text-ink-2">{shown.candidate_config}</b> <span className="font-mono">{shown.candidate_run_id}</span> ({shown.candidate_provenance})</span>
                </div>
                {shown.reasons.map((r) => (
                  <div key={r} className="mt-3 rounded-xl border border-warn/40 bg-warn-soft text-warn px-4 py-2.5 text-[0.9rem]">{r}</div>
                ))}

                <div className="grid md:grid-cols-2 2xl:grid-cols-3 gap-4 mt-5">
                  {shown.rules.map((r, i) => <RuleCard key={r.id} r={r} index={i} onCase={openGateCase} />)}
                </div>

                <Card className="p-4 mt-5 flex items-center gap-3">
                  <TerminalSquare size={18} className="text-accent shrink-0" />
                  <div className="min-w-0 flex-1">
                    <div className="text-[0.78rem] text-muted">Same check in CI (GitHub Actions runs exactly this):</div>
                    <code className="font-mono text-[0.85rem] text-ink break-all">{shown.cli}</code>
                  </div>
                  <Button variant="ghost" icon={<Copy size={15} />} onClick={() => {
                    navigator.clipboard?.writeText(shown.cli).then(() => { setCopied(true); setTimeout(() => setCopied(false), 1500); }).catch(() => undefined);
                  }}>{copied ? "Copied" : "Copy"}</Button>
                </Card>
              </motion.div>
            ) : (
              <motion.div key="idle" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                <Card className="p-10 text-center border-dashed">
                  <motion.div className="mx-auto w-20 h-20 rounded-3xl grid place-items-center bg-accent-soft text-accent mb-4"
                    animate={{ scale: [1, 1.06, 1] }} transition={{ duration: 2.4, repeat: Infinity }}>
                    <ShieldCheck size={40} />
                  </motion.div>
                  <div className="text-xl font-semibold text-ink">{gate ? "Candidate changed" : "Ready to check"}</div>
                  <div className="text-muted mt-1">
                    {gate ? "Click Run release gate to evaluate the newly selected candidate." : "Pick a candidate run, then click Run release gate. It is compared with the approved reference."}
                  </div>
                </Card>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>

      <Modal
        open={approveOpen}
        onClose={() => setApproveOpen(false)}
        title="Approve this run as the new reference?"
        actions={<><Button variant="ghost" onClick={() => setApproveOpen(false)}>Cancel</Button><Button variant="danger" onClick={approve}>Approve</Button></>}
      >
        This overwrites <code className="font-mono">runs/reference.json</code>. Every future gate compares against it — and CI uses the committed copy.
        For the workshop, the reference should stay the approved <b>B · Improved</b> run.
      </Modal>
    </div>
  );
}

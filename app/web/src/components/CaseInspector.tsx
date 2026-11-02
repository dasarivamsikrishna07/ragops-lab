import { CheckCircle2, CircleAlert, XCircle } from "lucide-react";
import { caseStatus, caseTypeLabel, cx, pct } from "../lib";
import { useStore } from "../store";
import { Badge, Drawer, SectionChip } from "./ui";

export function CaseInspector() {
  const { inspect, closeCase, datasetCases, openManual } = useStore();
  const c = inspect?.run.cases.find((x) => x.case_id === inspect.caseId);
  const ds = c ? datasetCases[c.case_id] : undefined;
  const rel = new Set(ds?.relevant_sections ?? []);
  const mis = new Set(ds?.misleading_sections ?? []);
  const status = c ? caseStatus(c) : "PASS";

  return (
    <Drawer
      open={!!c}
      onClose={closeCase}
      width={760}
      title={
        c && (
          <span className="flex items-center gap-2.5 flex-wrap">
            <span className="font-mono text-accent">{c.case_id}</span>
            <Badge>{caseTypeLabel(c.case_type)}</Badge>
            <Badge tone={status === "PASS" ? "pass" : status === "FAIL" ? "fail" : "warn"} icon={status === "PASS" ? <CheckCircle2 size={13} /> : <XCircle size={13} />}>
              {status}
            </Badge>
            <span className="text-muted font-normal text-[0.85rem]">· {inspect?.run.config.label}</span>
          </span>
        )
      }
    >
      {c && (
        <div className="space-y-5">
          <div>
            <div className="text-[0.75rem] font-semibold uppercase tracking-wider text-muted mb-1">Question</div>
            <div className="text-[1.15rem] font-medium text-ink leading-snug">{c.question}</div>
            <div className="text-[0.9rem] text-ink-2 mt-2"><span className="text-muted">Expected: </span>{c.expected_behavior}</div>
          </div>

          {!c.passed && c.failure_reason && (
            <div className="rounded-xl border border-fail/40 bg-fail-soft p-4">
              <div className="flex items-center gap-2 font-semibold text-fail"><CircleAlert size={17} /> Why it failed</div>
              <div className="text-ink mt-1">{c.failure_reason}</div>
              {c.failure_layer && <div className="text-[0.82rem] text-muted mt-1">Failure layer: <b className="text-ink-2">{c.failure_layer}</b></div>}
            </div>
          )}

          <div>
            <div className="text-[0.75rem] font-semibold uppercase tracking-wider text-muted mb-1.5">Model answer</div>
            <div className={cx("rounded-xl border-l-4 border border-line bg-surface-2 p-4 text-[1.02rem] leading-relaxed text-ink", c.passed ? "border-l-pass" : "border-l-fail")}>
              {c.answer || <i className="text-muted">(no answer)</i>}
            </div>
            <div className="flex flex-wrap gap-x-5 gap-y-1 mt-2 text-[0.85rem] text-ink-2">
              <span>Expected: <b>{c.expected_answerable ? "answer" : "abstain"}</b></span>
              <span>Got: <b>{c.predicted_answerable === null ? "—" : c.predicted_answerable ? "answered" : "abstained"}</b></span>
              {!!c.citations_raw?.length && (
                <span className="flex items-center gap-1.5">Cited: {c.citations_raw.map((s) => <SectionChip key={s} id={s} onClick={() => openManual(s)} />)}</span>
              )}
            </div>
            {!!c.missing_facts?.length && (
              <div className="text-[0.85rem] text-warn mt-1.5">Missing required facts: {c.missing_facts.map((g) => g[0]).join(", ")}</div>
            )}
            {!!c.legacy_contamination?.length && (
              <div className="text-[0.85rem] text-fail mt-1">Used superseded 2025 values: {c.legacy_contamination.map((g) => g[0]).join(", ")}</div>
            )}
          </div>

          <div>
            <div className="flex items-center justify-between mb-1.5">
              <div className="text-[0.75rem] font-semibold uppercase tracking-wider text-muted">Retrieved evidence</div>
              <div className="text-[0.82rem] text-ink-2 tabular">
                Recall@k {pct(c.retrieval.recall_at_k ?? null)} · MRR {c.retrieval.mrr?.toFixed(2) ?? "—"}
              </div>
            </div>
            {c.retrieved.length === 0 && <div className="text-muted text-[0.9rem]">Nothing retrieved.</div>}
            <div className="space-y-2">
              {c.retrieved.map((r) => {
                const legacy = r.section_id.startsWith("APX");
                return (
                  <div key={`${r.rank}-${r.chunk_id ?? r.section_id}`} className={cx("rounded-xl border p-3", legacy ? "border-fail/40 bg-fail-soft" : "border-line bg-surface-2")}>
                    <div className="flex items-center gap-2 mb-1 flex-wrap">
                      <span className="text-muted text-[0.8rem] tabular">#{r.rank}</span>
                      <SectionChip id={r.section_id} onClick={() => openManual(r.section_id)} />
                      <span className="text-[0.85rem] text-ink-2">{r.section_title}</span>
                      {rel.has(r.section_id) && <Badge tone="pass">relevant</Badge>}
                      {mis.has(r.section_id) && <Badge tone="fail">misleading</Badge>}
                    </div>
                    <div className="text-[0.88rem] text-ink-2 leading-relaxed">{r.text}</div>
                  </div>
                );
              })}
            </div>
            {!!c.retrieval.missing_sections?.length && (
              <div className="mt-2 text-[0.88rem] text-warn">Needed but never retrieved: {c.retrieval.missing_sections.join(", ")}</div>
            )}
          </div>

          {c.judge && (
            <div className="rounded-xl border border-line bg-surface-2 p-4">
              <div className="text-[0.75rem] font-semibold uppercase tracking-wider text-muted mb-1">LLM judge · {c.judge.model} · informational only</div>
              {c.judge.error ? (
                <div className="text-warn text-[0.9rem]">Judge error: {c.judge.error}</div>
              ) : (
                <>
                  <div className="flex gap-2 mb-1.5">
                    <Badge tone={c.judge.faithfulness === "supported" ? "pass" : "warn"}>faithfulness: {String(c.judge.faithfulness)}</Badge>
                    <Badge tone={c.judge.relevance === "relevant" ? "pass" : "warn"}>relevance: {String(c.judge.relevance)}</Badge>
                  </div>
                  <div className="text-[0.88rem] text-ink-2">{c.judge.reasoning}</div>
                </>
              )}
            </div>
          )}
        </div>
      )}
    </Drawer>
  );
}

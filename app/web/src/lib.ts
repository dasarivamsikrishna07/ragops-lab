import type { AskRecord, CaseResult, ConfigKey } from "./api";

export const pct = (v: number | null | undefined, digits = 0) =>
  v === null || v === undefined ? "—" : `${(v * 100).toFixed(digits)}%`;

export const num = (v: number | null | undefined, digits = 0) =>
  v === null || v === undefined ? "—" : v.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });

export const usd = (v: number | null | undefined, digits = 6) =>
  v === null || v === undefined ? "unavailable" : `$${v.toFixed(digits)}`;

export const ms = (v: number | null | undefined) =>
  v === null || v === undefined ? "—" : v >= 1000 ? `${(v / 1000).toFixed(1)} s` : `${Math.round(v)} ms`;

export const shortDate = (iso: string | null | undefined) => {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
};

export const seriesVar = (k: string): string =>
  ({ A: "var(--series-a)", B: "var(--series-b)", C: "var(--series-c)", D: "var(--series-d)" } as Record<string, string>)[k] ?? "var(--accent)";

export const configKeyOf = (name: string): ConfigKey =>
  (name.startsWith("A") ? "A" : name.startsWith("B") ? "B" : name.startsWith("D") ? "D" : "C");

export const CONFIG_SHORT: Record<ConfigKey, string> = { A: "Baseline", B: "Improved", C: "Cost-cut", D: "Hybrid + STAIR" };

export const isLegacy = (sectionId: string) => sectionId.startsWith("APX");

export const caseTypeLabel = (t: string) =>
  ({
    direct: "Direct",
    multi_section: "Multi-section",
    unanswerable: "Unanswerable",
    false_premise: "False premise",
    distractor: "Outdated-policy trap",
  } as Record<string, string>)[t] ?? t;

export type Verdict = "answered" | "declined" | "legacy" | "error";

/** Same rule as before: citing a superseded 2025 policy is only a red flag when the system ANSWERED from it. */
export function verdictOf(rec: AskRecord): Verdict {
  if (rec.error && !rec.parse_ok) return "error";
  const citesLegacy = rec.citations.some(isLegacy);
  if (rec.answerable && citesLegacy) return "legacy";
  return rec.answerable ? "answered" : "declined";
}

export function caseStatus(c: CaseResult): "PASS" | "FAIL" | "ERROR" {
  if (c.errored) return "ERROR";
  return c.passed ? "PASS" : "FAIL";
}

export function cx(...parts: (string | false | null | undefined)[]) {
  return parts.filter(Boolean).join(" ");
}

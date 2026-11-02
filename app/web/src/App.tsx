import { motion } from "motion/react";
import { BookOpen, FlaskConical, Gauge, KeyRound, Moon, Building2, ShieldCheck, Sun, Telescope, TriangleAlert, MessageSquareText } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import type { Mode } from "./api";
import { Button, Modal, Segmented } from "./components/ui";
import { ManualDrawer } from "./components/Manual";
import { CaseInspector } from "./components/CaseInspector";
import { cx } from "./lib";
import { useStore, type TabId } from "./store";
import AskPage from "./pages/Ask";
import EvaluatePage from "./pages/Evaluate";
import ExperimentsPage from "./pages/Experiments";
import GatePage from "./pages/Gate";
import OpsPage from "./pages/Ops";

const TABS: { id: TabId; label: string; act: string; icon: ReactNode }[] = [
  { id: "ask", label: "Ask HR", act: "Act 1", icon: <MessageSquareText size={17} /> },
  { id: "evaluate", label: "Evaluate", act: "Act 2", icon: <FlaskConical size={17} /> },
  { id: "experiments", label: "Experiments", act: "Act 3", icon: <Gauge size={17} /> },
  { id: "gate", label: "Release Gate", act: "Act 4", icon: <ShieldCheck size={17} /> },
  { id: "ops", label: "LLMOps", act: "Ops", icon: <Telescope size={17} /> },
];

function useTheme(): [string, () => void] {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || "dark");
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("ragops-theme", theme);
    } catch {
      /* private mode */
    }
  }, [theme]);
  return [theme, () => setTheme((t) => (t === "dark" ? "light" : "dark"))];
}

function ModeControl() {
  const { mode, setMode, meta, quota } = useStore();
  const [pending, setPending] = useState<Mode | null>(null);
  const gen = quota?.models.find((m) => m.model === quota.generator_model);
  const choose = (m: Mode) => {
    if (m === "cached") return setMode(m);
    setPending(m);
  };
  return (
    <>
      <Segmented<Mode>
        ariaLabel="Inference mode"
        size="sm"
        value={mode}
        onChange={choose}
        options={[
          { value: "cached", label: "Cached", title: "Replay recorded REAL responses only — no API calls" },
          { value: "auto", label: "Auto", title: "Use a recorded response when one exists, otherwise call Gemini" },
          { value: "live", label: "Live", title: "Always call Gemini (uses free-tier quota)" },
        ]}
      />
      <Modal
        open={pending !== null}
        onClose={() => setPending(null)}
        title={pending === "live" ? "Switch to LIVE mode?" : "Switch to AUTO mode?"}
        actions={
          <>
            <Button variant="ghost" onClick={() => setPending(null)}>Stay on Cached</Button>
            <Button
              disabled={!meta?.has_key}
              onClick={() => {
                if (pending) setMode(pending);
                setPending(null);
              }}
            >
              Switch to {pending === "live" ? "Live" : "Auto"}
            </Button>
          </>
        }
      >
        {!meta?.has_key ? (
          <p>No <code className="font-mono">GEMINI_API_KEY</code> was found in <code className="font-mono">.env</code>, so live calls are unavailable. Recorded real responses still work in Cached mode.</p>
        ) : (
          <>
            <p>
              {pending === "live"
                ? "Every question will call Gemini, even if a recorded response exists."
                : "Questions with a recorded response replay it; new questions call Gemini."}{" "}
              Each config answered costs one call; an evaluation run costs ~28 calls (+ up to 28 for the judge).
            </p>
            {gen && (
              <p className="mt-2">
                Free-tier generator quota today: <b className="text-ink">{gen.used}</b> used
                {gen.left !== null && <> · about <b className="text-ink">{gen.left}</b> left</>} (observed limit, approximate).
              </p>
            )}
          </>
        )}
      </Modal>
    </>
  );
}

function QuotaPill() {
  const { quota } = useStore();
  const gen = quota?.models.find((m) => m.model === quota.generator_model);
  if (!gen || gen.observed_limit === null) return null;
  const left = gen.left ?? 0;
  const frac = Math.min(1, gen.used / gen.observed_limit);
  const tone = left < 20 ? "var(--fail)" : left < 50 ? "var(--warn)" : "var(--pass)";
  return (
    <div className="hidden 2xl:flex items-center gap-2 text-[0.78rem] text-muted whitespace-nowrap" title={`${gen.model}: ${gen.used} calls since the last reset (logged + estimated). Observed limit ≈ ${gen.observed_limit}/day.`}>
      <div className="w-16 h-1.5 rounded-full bg-surface-3 overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${frac * 100}%`, background: tone }} />
      </div>
      <span className="tabular">~{left} left</span>
    </div>
  );
}

export default function App() {
  const { tab, gotoTab, meta, metaError, openManual } = useStore();
  const [theme, toggleTheme] = useTheme();

  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-30 border-b border-line bg-[color-mix(in_srgb,var(--bg)_82%,transparent)] backdrop-blur-xl">
        <div className="mx-auto max-w-[1680px] px-6 h-[68px] flex items-center gap-3">
          <div className="flex items-center gap-2.5 shrink-0">
            <motion.div
              className="w-9 h-9 rounded-xl grid place-items-center bg-accent text-accent-ink"
              animate={{ rotate: [0, 8, 0] }}
              transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
            >
              <Building2 size={20} />
            </motion.div>
            <div className="leading-tight">
              <div className="font-bold tracking-tight text-ink whitespace-nowrap">RAGOps Lab</div>
              <div className="text-[0.72rem] text-muted hidden 2xl:block whitespace-nowrap">Nimbus HR Assistant</div>
            </div>
          </div>

          <nav className="flex items-center gap-0.5 ml-2" aria-label="Acts">
            {TABS.map((t) => {
              const active = t.id === tab;
              return (
                <button
                  key={t.id}
                  onClick={() => gotoTab(t.id)}
                  aria-current={active ? "page" : undefined}
                  className={cx(
                    "relative px-3 py-2 rounded-xl text-[0.92rem] font-semibold transition-colors cursor-pointer whitespace-nowrap",
                    active ? "text-ink" : "text-muted hover:text-ink",
                  )}
                >
                  {active && (
                    <motion.span layoutId="tab-pill" className="absolute inset-0 rounded-xl bg-surface-2 border border-line"
                      transition={{ type: "spring", stiffness: 500, damping: 40 }} />
                  )}
                  <span className="relative flex items-center gap-2">
                    {t.icon}
                    <span>{t.label}</span>
                    <span className={cx("hidden 2xl:inline text-[0.66rem] font-bold uppercase tracking-wider rounded px-1.5 py-px", active ? "bg-accent text-accent-ink" : "bg-surface-3 text-muted")}>
                      {t.act}
                    </span>
                  </span>
                </button>
              );
            })}
          </nav>

          <div className="ml-auto flex items-center gap-2.5 shrink-0">
            <QuotaPill />
            <ModeControl />
            <span
              className={cx("inline-flex items-center gap-1.5 text-[0.78rem] font-medium", meta?.has_key ? "text-pass" : "text-warn")}
              title={meta?.has_key ? "Gemini API key found in .env" : "No GEMINI_API_KEY — cached mode only"}
            >
              <KeyRound size={17} />
            </span>
            <button onClick={() => openManual(null)} className="p-2 rounded-xl text-muted hover:text-ink hover:bg-surface-2 cursor-pointer" title="Open the employee handbook" aria-label="Open the employee handbook">
              <BookOpen size={19} />
            </button>
            <button onClick={toggleTheme} className="p-2 rounded-xl text-muted hover:text-ink hover:bg-surface-2 cursor-pointer" title="Toggle light / dark" aria-label="Toggle light or dark theme">
              {theme === "dark" ? <Sun size={19} /> : <Moon size={19} />}
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-[1680px] px-6 py-6">
        {metaError && (
          <div className="card p-5 mb-5 text-fail">Could not reach the RAGOps API: {metaError}. Is <code className="font-mono">python -m app.server</code> running?</div>
        )}
        {TABS.map((t) => (
          // Pages stay mounted so results survive tab switches; only the active one is shown.
          <motion.section
            key={t.id}
            hidden={t.id !== tab}
            aria-label={t.label}
            initial={false}
            animate={t.id === tab ? { opacity: 1, y: 0 } : { opacity: 0, y: 10 }}
            transition={{ duration: 0.28, ease: "easeOut" }}
          >
            {t.id === "ask" && <AskPage />}
            {t.id === "evaluate" && <EvaluatePage />}
            {t.id === "experiments" && <ExperimentsPage />}
            {t.id === "gate" && <GatePage />}
            {t.id === "ops" && <OpsPage />}
          </motion.section>
        ))}
      </main>

      <footer className="border-t border-line">
        <div className="mx-auto max-w-[1680px] px-6 py-2.5 flex items-center gap-2 text-[0.78rem] text-warn">
          <TriangleAlert size={14} />
          <span>{meta?.disclaimer ?? "FICTIONAL TRAINING EXAMPLE — Nimbus Technologies is fictional."}</span>
          {meta && (
            <span className="ml-auto text-muted font-mono hidden md:inline">
              gen {meta.models.generator.model} · judge {meta.models.judge.model} · dataset {meta.dataset.version} ({meta.dataset.cases} cases)
            </span>
          )}
        </div>
      </footer>

      <ManualDrawer />
      <CaseInspector />
    </div>
  );
}

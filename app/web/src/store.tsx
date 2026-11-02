import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, type DatasetCase, type Meta, type Mode, type Quota, type Run, type RunBrief, type Section } from "./api";

interface Store {
  meta: Meta | null;
  metaError: string | null;
  mode: Mode;
  setMode: (m: Mode) => void;
  runs: RunBrief[];
  refreshRuns: () => Promise<void>;
  refreshMeta: () => Promise<void>;
  manual: Section[];
  datasetCases: Record<string, DatasetCase>;
  quota: Quota | null;
  refreshQuota: () => void;
  manualSection: string | null | undefined; // undefined = closed, null = open at top
  openManual: (sectionId?: string | null) => void;
  closeManual: () => void;
  inspect: { run: Run; caseId: string } | null;
  openCase: (run: Run, caseId: string) => void;
  closeCase: () => void;
  gotoTab: (tab: TabId) => void;
  tab: TabId;
}

export type TabId = "ask" | "evaluate" | "experiments" | "gate" | "ops";

const Ctx = createContext<Store | null>(null);

export function StoreProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode>("cached");
  const [runs, setRuns] = useState<RunBrief[]>([]);
  const [manual, setManual] = useState<Section[]>([]);
  const [datasetCases, setDatasetCases] = useState<Record<string, DatasetCase>>({});
  const [quota, setQuota] = useState<Quota | null>(null);
  const [manualSection, setManualSection] = useState<string | null | undefined>(undefined);
  const [inspect, setInspect] = useState<{ run: Run; caseId: string } | null>(null);
  const [tab, setTab] = useState<TabId>(() => (location.hash.replace("#", "") as TabId) || "ask");

  const refreshRuns = useCallback(async () => setRuns(await api.runs()), []);
  const refreshMeta = useCallback(async () => {
    try {
      setMeta(await api.meta());
      setMetaError(null);
    } catch (e) {
      setMetaError(String((e as Error).message));
    }
  }, []);
  const refreshQuota = useCallback(() => {
    api.quota().then(setQuota).catch(() => setQuota(null));
  }, []);

  useEffect(() => {
    refreshMeta();
    refreshRuns().catch(() => undefined);
    refreshQuota();
    api.manual().then(setManual).catch(() => undefined);
    api.dataset().then((d) => setDatasetCases(Object.fromEntries(d.cases.map((c) => [c.id, c])))).catch(() => undefined);
  }, [refreshMeta, refreshRuns, refreshQuota]);

  useEffect(() => {
    const valid: TabId[] = ["ask", "evaluate", "experiments", "gate", "ops"];
    if (!valid.includes(tab)) setTab("ask");
    history.replaceState(null, "", `#${tab}`);
  }, [tab]);

  const value: Store = {
    meta, metaError, mode, setMode, runs, refreshRuns, refreshMeta, manual, datasetCases, quota, refreshQuota,
    manualSection,
    openManual: (s) => setManualSection(s ?? null),
    closeManual: () => setManualSection(undefined),
    inspect,
    openCase: (run, caseId) => setInspect({ run, caseId }),
    closeCase: () => setInspect(null),
    tab,
    gotoTab: setTab,
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useStore(): Store {
  const s = useContext(Ctx);
  if (!s) throw new Error("useStore outside provider");
  return s;
}

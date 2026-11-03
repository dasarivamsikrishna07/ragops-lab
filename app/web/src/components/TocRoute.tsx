import { motion } from "motion/react";
import { ChevronRight, ListTree } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type TocResponse } from "../api";
import { cx } from "../lib";
import { useStore } from "../store";
import { Badge } from "./ui";

// One fetch per question for the whole session — the route is deterministic in cached mode.
const cache = new Map<string, Promise<TocResponse>>();
const fetchToc = (q: string) => {
  if (!cache.has(q)) cache.set(q, api.toc(q).catch((e) => { cache.delete(q); throw e; }));
  return cache.get(q)!;
};

export const STAIR_LABEL = "STAIR-inspired (zero-shot ToC router) — not the STAIR model";

/** The handbook's Table of Contents with the router's top-3 leaves highlighted (config D). */
export function TocRoutePanel({ question }: { question: string }) {
  const { openManual } = useStore();
  const [toc, setToc] = useState<TocResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    setToc(null);
    setError(null);
    fetchToc(question).then((t) => alive && setToc(t)).catch((e) => alive && setError(String((e as Error).message)));
    return () => {
      alive = false;
    };
  }, [question]);

  const top = (toc?.route ?? []).slice(0, 3);
  const rankOf = new Map(top.map((r) => [r.section_id, r.rank]));
  const hotChapters = new Set(top.map((r) => r.chapter_id));

  return (
    <div className="rounded-xl border border-series-d/40 bg-surface-2 px-3.5 py-3" data-testid="toc-route">
      <div className="flex items-center gap-2 flex-wrap">
        <ListTree size={15} className="text-series-d" />
        <span className="text-[0.8rem] font-semibold uppercase tracking-wider text-ink">ToC route (STAIR-inspired)</span>
        <span className="text-[0.72rem] text-muted">{STAIR_LABEL}</span>
      </div>

      {error && <div className="text-[0.82rem] text-fail mt-2">ToC unavailable: {error}</div>}
      {!toc && !error && <div className="skeleton h-16 w-full mt-2" />}

      {toc && (
        <>
          {top.length > 0 ? (
            <div className="mt-2 text-[0.84rem] text-ink flex items-center gap-1 flex-wrap">
              <span className="text-muted">Top route:</span>
              {top[0].path.split(" › ").map((p, i, a) => (
                <span key={i} className="inline-flex items-center gap-1">
                  <span className={i === a.length - 1 ? "font-semibold" : "text-ink-2"}>{p}</span>
                  {i < a.length - 1 && <ChevronRight size={13} className="text-muted" />}
                </span>
              ))}
            </div>
          ) : (
            <div className="mt-2 text-[0.82rem] text-warn">Route {toc.note ?? "not available"}</div>
          )}

          <div className="mt-2 grid grid-cols-1 gap-1">
            {toc.chapters.map((ch) => {
              const hot = hotChapters.has(ch.id);
              return (
                <div key={ch.id} className={cx("rounded-lg px-2 py-1", ch.superseded && "opacity-55", hot && "bg-surface-3")}>
                  <div className="flex items-center gap-2 text-[0.8rem]">
                    <span className="font-mono text-muted w-9 shrink-0">{ch.id}</span>
                    <span className={cx("truncate", hot ? "text-ink font-semibold" : "text-ink-2")}>{ch.title}</span>
                    {ch.superseded && <Badge tone="neutral" className="!text-[0.62rem] !px-1.5">superseded</Badge>}
                    {!hot && <span className="ml-auto text-[0.72rem] text-muted tabular shrink-0">{ch.leaves.length} §</span>}
                  </div>
                  {hot && (
                    <div className="flex flex-wrap gap-1 mt-1 ml-11">
                      {ch.leaves.map((l) => {
                        const r = rankOf.get(l.id);
                        return (
                          <motion.button
                            key={l.id}
                            initial={r ? { scale: 0.85, opacity: 0 } : false}
                            animate={{ scale: 1, opacity: 1 }}
                            transition={{ delay: 0.3 + (r ?? 0) * 0.08 }}
                            onClick={() => openManual(l.id)}
                            title={`${l.id} · ${l.title}${r ? ` — route rank ${r}` : ""}`}
                            className={cx(
                              "inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[0.74rem] cursor-pointer max-w-full",
                              r ? "border-series-d bg-surface text-ink font-semibold" : "border-line text-muted hover:text-ink",
                            )}
                          >
                            {r && <span className="rounded bg-series-d text-white px-1 text-[0.66rem] tabular">#{r}</span>}
                            <span className="font-mono">{l.id}</span>
                            <span className="truncate max-w-[12rem]">{l.title}</span>
                          </motion.button>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
          {top.length > 0 && (
            <div className="text-[0.72rem] text-muted mt-1.5">
              Superseded chapter is ranked after every current leaf (our structure prior). ToC {toc.toc_hash}
            </div>
          )}
        </>
      )}
    </div>
  );
}

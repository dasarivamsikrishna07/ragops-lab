import { BookOpen } from "lucide-react";
import { useEffect, useRef } from "react";
import { cx } from "../lib";
import { useStore } from "../store";
import { Badge, Drawer } from "./ui";

export function ManualDrawer() {
  const { manual, manualSection, closeManual } = useStore();
  const refs = useRef<Record<string, HTMLDivElement | null>>({});
  const open = manualSection !== undefined;

  useEffect(() => {
    if (!open || !manualSection) return;
    const t = setTimeout(() => refs.current[manualSection]?.scrollIntoView({ behavior: "smooth", block: "start" }), 320);
    return () => clearTimeout(t);
  }, [open, manualSection]);

  return (
    <Drawer
      open={open}
      onClose={closeManual}
      width={720}
      title={
        <span className="flex items-center gap-2">
          <BookOpen size={19} /> Nimbus Employee Handbook 2026
          <span className="text-muted font-normal text-[0.85rem]">· the knowledge base the assistant retrieves from</span>
        </span>
      }
    >
      <div className="space-y-3">
        {manual.map((s) => {
          const target = s.section_id === manualSection;
          return (
            <div
              key={s.section_id}
              ref={(el) => {
                refs.current[s.section_id] = el;
              }}
              className={cx(
                "rounded-xl border p-4 scroll-mt-4 transition-colors",
                s.legacy ? "border-fail/40 bg-fail-soft" : "border-line bg-surface-2",
                target && "ring-2 ring-accent",
              )}
            >
              <div className="flex items-center gap-2 mb-1.5">
                <span className={cx("font-mono font-semibold text-[0.85rem]", s.legacy ? "text-fail" : "text-accent")}>{s.section_id}</span>
                <span className="font-semibold text-ink">{s.title}</span>
                {s.legacy && <Badge tone="fail">2025 · superseded</Badge>}
              </div>
              <p className="text-ink-2 text-[0.92rem] leading-relaxed whitespace-pre-line">{s.text}</p>
            </div>
          );
        })}
      </div>
    </Drawer>
  );
}

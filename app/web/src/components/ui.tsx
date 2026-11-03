import { AnimatePresence, motion, animate, useMotionValue, useTransform } from "motion/react";
import { X } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { cx } from "../lib";

export type Tone = "pass" | "fail" | "warn" | "info" | "accent" | "neutral";

const toneCls: Record<Tone, string> = {
  pass: "bg-pass-soft text-pass border-pass/40",
  fail: "bg-fail-soft text-fail border-fail/40",
  warn: "bg-warn-soft text-warn border-warn/40",
  info: "bg-info-soft text-info border-info/40",
  accent: "bg-accent-soft text-accent border-accent/40",
  neutral: "bg-surface-2 text-ink-2 border-line",
};

export function Badge({ tone = "neutral", children, icon, big, className }: {
  tone?: Tone; children: ReactNode; icon?: ReactNode; big?: boolean; className?: string;
}) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 rounded-full border font-semibold tracking-wide uppercase whitespace-nowrap",
        big ? "px-3.5 py-1.5 text-[0.82rem]" : "px-2.5 py-0.5 text-[0.7rem]",
        toneCls[tone],
        className,
      )}
    >
      {icon}
      {children}
    </span>
  );
}

export function Card({ children, className, ...rest }: { children: ReactNode; className?: string } & React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cx("card", className)} {...rest}>
      {children}
    </div>
  );
}

export function SectionTitle({ eyebrow, title, right }: { eyebrow?: string; title: ReactNode; right?: ReactNode }) {
  return (
    <div className="flex items-end justify-between gap-4 mb-3">
      <div>
        {eyebrow && <div className="text-[0.72rem] font-semibold uppercase tracking-[0.14em] text-accent mb-1">{eyebrow}</div>}
        <h2 className="text-xl font-semibold tracking-tight text-ink">{title}</h2>
      </div>
      {right}
    </div>
  );
}

export function Button({ children, onClick, variant = "primary", disabled, icon, className, title, type = "button", ...rest }: {
  children: ReactNode; onClick?: () => void; variant?: "primary" | "ghost" | "danger"; disabled?: boolean;
  icon?: ReactNode; className?: string; title?: string; type?: "button" | "submit";
} & Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, "onClick" | "type">) {
  const v = {
    primary: "bg-accent text-accent-ink hover:brightness-110 shadow-[0_8px_24px_-10px_var(--accent)]",
    ghost: "bg-surface-2 text-ink border border-line hover:border-line-strong",
    danger: "bg-fail text-white hover:brightness-110",
  }[variant];
  return (
    <button
      type={type}
      title={title}
      onClick={onClick}
      disabled={disabled}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 font-semibold text-[0.95rem] transition-all",
        "disabled:opacity-40 disabled:cursor-not-allowed active:scale-[0.98] cursor-pointer",
        v,
        className,
      )}
      {...rest}
    >
      {icon}
      {children}
    </button>
  );
}

export function Segmented<T extends string>({ value, options, onChange, size = "md", ariaLabel }: {
  value: T; options: { value: T; label: ReactNode; title?: string }[]; onChange: (v: T) => void;
  size?: "sm" | "md"; ariaLabel: string;
}) {
  return (
    <div role="radiogroup" aria-label={ariaLabel} className="inline-flex rounded-xl bg-surface-2 border border-line p-1 gap-1">
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            role="radio"
            aria-checked={active}
            title={o.title}
            onClick={() => onChange(o.value)}
            className={cx(
              "relative rounded-lg font-semibold transition-colors cursor-pointer",
              size === "sm" ? "px-2.5 py-1 text-[0.8rem]" : "px-3.5 py-1.5 text-[0.9rem]",
              active ? "text-ink" : "text-muted hover:text-ink",
            )}
          >
            {active && (
              <motion.span
                layoutId={`seg-${ariaLabel}`}
                className="absolute inset-0 rounded-lg bg-surface border border-line-strong"
                transition={{ type: "spring", stiffness: 500, damping: 38 }}
              />
            )}
            <span className="relative inline-flex items-center gap-1.5">{o.label}</span>
          </button>
        );
      })}
    </div>
  );
}

export function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: ReactNode }) {
  return (
    <label className="inline-flex items-center gap-2.5 cursor-pointer select-none text-[0.92rem] text-ink-2">
      <button
        role="switch"
        aria-checked={checked}
        onClick={() => onChange(!checked)}
        className={cx("relative w-10 h-6 rounded-full transition-colors cursor-pointer", checked ? "bg-accent" : "bg-surface-3 border border-line")}
      >
        <motion.span
          className="absolute top-1 w-4 h-4 rounded-full bg-white shadow"
          animate={{ left: checked ? 20 : 4 }}
          transition={{ type: "spring", stiffness: 600, damping: 35 }}
        />
      </button>
      {label}
    </label>
  );
}

/** Animated count-up for headline numbers. `format` turns the tweened value into text. */
export function CountUp({ value, format }: { value: number; format: (v: number) => string }) {
  const mv = useMotionValue(0);
  const text = useTransform(mv, (v) => format(v));
  useEffect(() => {
    const c = animate(mv, value, { duration: 0.9, ease: [0.16, 1, 0.3, 1] });
    return () => c.stop();
  }, [value, mv]);
  return <motion.span className="tabular">{text}</motion.span>;
}

export function Stat({ label, value, sub, tone, big }: { label: string; value: ReactNode; sub?: ReactNode; tone?: Tone; big?: boolean }) {
  const color = tone === "pass" ? "text-pass" : tone === "fail" ? "text-fail" : tone === "warn" ? "text-warn" : "text-ink";
  return (
    <div className={cx("card px-5", big ? "py-4" : "py-3")}>
      <div className="text-[0.8rem] font-medium text-muted">{label}</div>
      <div className={cx("font-semibold tracking-tight leading-tight mt-1", big ? "text-[2.1rem]" : "text-[1.35rem]", color)}>{value}</div>
      {sub && <div className="text-[0.78rem] text-muted mt-0.5">{sub}</div>}
    </div>
  );
}

export function Drawer({ open, onClose, title, children, width = 640 }: {
  open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; width?: number;
}) {
  useEffect(() => {
    if (!open) return;
    const h = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [open, onClose]);
  return createPortal(
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            className="fixed inset-0 z-40 bg-black/45 backdrop-blur-[2px]"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
          />
          <motion.aside
            role="dialog"
            aria-modal="true"
            className="fixed right-0 top-0 bottom-0 z-50 bg-surface border-l border-line shadow-2xl flex flex-col"
            style={{ width: `min(${width}px, 96vw)` }}
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 380, damping: 40 }}
          >
            <div className="flex items-center justify-between gap-3 px-6 py-4 border-b border-line">
              <div className="font-semibold text-lg text-ink min-w-0">{title}</div>
              <button aria-label="Close" onClick={onClose} className="p-2 rounded-lg hover:bg-surface-2 text-muted hover:text-ink cursor-pointer">
                <X size={20} />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto scroll-thin px-6 py-5">{children}</div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>,
    document.body,
  );
}

export function Modal({ open, onClose, title, children, actions }: {
  open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; actions: ReactNode;
}) {
  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div className="fixed inset-0 z-[60] grid place-items-center bg-black/50 backdrop-blur-[2px] p-4"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose}>
          <motion.div
            role="alertdialog"
            aria-modal="true"
            className="card max-w-lg w-full p-6"
            initial={{ scale: 0.95, y: 10 }}
            animate={{ scale: 1, y: 0 }}
            exit={{ scale: 0.95, y: 10 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="text-lg font-semibold text-ink mb-2">{title}</div>
            <div className="text-ink-2 text-[0.95rem] leading-relaxed">{children}</div>
            <div className="flex justify-end gap-2 mt-5">{actions}</div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  );
}

export function SectionChip({ id, onClick, tag }: { id: string; onClick?: () => void; tag?: ReactNode }) {
  const legacy = id.startsWith("APX");
  return (
    <button
      onClick={onClick}
      title={legacy ? "Superseded 2025 policy — open in the handbook" : "Open this section in the handbook"}
      className={cx(
        "inline-flex items-center gap-1 rounded-md border px-2 py-0.5 font-mono text-[0.8rem] font-medium cursor-pointer transition-colors",
        legacy ? "border-fail/50 bg-fail-soft text-fail hover:border-fail" : "border-line bg-surface-2 text-ink hover:border-accent",
      )}
    >
      {id}
      {tag}
    </button>
  );
}

export function Empty({ icon, title, children }: { icon: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="card p-10 text-center">
      <div className="mx-auto mb-3 w-12 h-12 grid place-items-center rounded-2xl bg-accent-soft text-accent">{icon}</div>
      <div className="font-semibold text-ink">{title}</div>
      {children && <div className="text-muted text-[0.92rem] mt-1">{children}</div>}
    </div>
  );
}

export function ErrorNote({ children }: { children: ReactNode }) {
  return <div className="rounded-xl border border-fail/40 bg-fail-soft text-fail px-4 py-3 text-[0.92rem]">{children}</div>;
}

export function SeriesDot({ k, size = 10 }: { k: string; size?: number }) {
  const color = ({ A: "var(--series-a)", B: "var(--series-b)", C: "var(--series-c)", D: "var(--series-d)" } as Record<string, string>)[k];
  return <span aria-hidden className="inline-block rounded-full shrink-0" style={{ width: size, height: size, background: color }} />;
}

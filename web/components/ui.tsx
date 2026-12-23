import type { Dimension, Obs } from "@/lib/types";

export const pct = (v: number) => `${Math.round(v * 100)}%`;
export const num = (v: number) => v.toLocaleString("en-US");
export const short = (path: string) => path.split("/").filter(Boolean).slice(-2).join("/") || path;

export const button = "rounded-md border border-line bg-card px-3 py-2 text-sm font-medium hover:border-accent cursor-pointer";
export const primary = "rounded-md bg-accent px-3 py-2 text-sm font-medium text-white cursor-pointer";

export function Title({ children, sub }: { children: React.ReactNode; sub?: React.ReactNode }) {
  return <header className="mb-6"><h1 className="text-3xl">{children}</h1>{sub && <p className="mt-1 max-w-2xl text-sm text-muted">{sub}</p>}</header>;
}

export function Card({ title, children, className = "" }: { title?: string; children: React.ReactNode; className?: string }) {
  return <section className={`rounded-xl border border-line bg-card p-5 ${className}`}>{title && <h2 className="mb-3 text-xl">{title}</h2>}{children}</section>;
}

export function Stat({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="rounded-xl border border-line bg-card p-4">
      <div className="text-xs text-muted">{label}</div>
      <div className="mt-1 font-mono text-3xl">{value}</div>
      {hint && <div className="mt-1 text-xs text-muted">{hint}</div>}
    </div>
  );
}

export function Bar({ value, label }: { value: number; label: string }) {
  return (
    <div role="img" aria-label={label} title={label} className="h-2 w-full overflow-hidden rounded-r bg-line/60">
      <div className="h-full rounded-r bg-accent" style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
    </div>
  );
}

export const MISSING: Record<string, string> = {
  insufficient_evidence: "Not enough evidence yet",
  needs_model_analysis: "Needs model analysis",
};

export function Score({ d }: { d: Dimension }) {
  return (
    <div className="py-2">
      <div className="mb-1 flex items-baseline justify-between gap-3">
        <span className="text-sm font-medium">{d.label}</span>
        {d.score === null
          ? <span className="text-sm text-muted">{MISSING[d.status]}</span>
          : <span className="font-mono text-lg">{d.score}<span className="text-xs text-muted"> / 100</span></span>}
      </div>
      {d.score === null ? <div className="h-2 rounded border border-dashed border-line" /> : <Bar value={d.score / 100} label={`${d.label}: ${d.score} of 100`} />}
      <div className="mt-1 text-xs text-muted">Confidence {pct(d.confidence)}</div>
    </div>
  );
}

export function Evidence({ items }: { items: Obs[] }) {
  if (!items.length) return <p className="text-sm text-muted">No evidence recorded.</p>;
  return (
    <ul className="space-y-2">
      {items.map((o, i) => (
        <li key={i} className="border-l-2 border-line pl-3 text-sm">
          <div>{o.note}</div>
          {o.excerpt && <blockquote className="mt-1 text-muted">&ldquo;{o.excerpt}&rdquo;</blockquote>}
          <a className="font-mono text-xs text-muted underline" href={`/sessions?s=${encodeURIComponent(o.session_key)}`}>
            {o.ts?.slice(0, 10) ?? "undated"} · {short(o.repo)} · events {o.refs.join(", ")}
          </a>
        </li>
      ))}
    </ul>
  );
}

export function Empty() {
  return (
    <Card title="No reports yet">
      <p className="mb-3 text-sm text-muted">Analysis runs on your machine. Create an API token under Settings, then run:</p>
      <pre className="overflow-x-auto rounded-md bg-paper p-3 font-mono text-sm">{"builderlens login\nbuilderlens analyze\nbuilderlens push"}</pre>
    </Card>
  );
}
